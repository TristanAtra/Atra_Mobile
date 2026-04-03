"""
Prompt A/B comparison runner.

Sends the same market-data context through multiple prompt variants
(defined in a YAML config) and saves every LLM response side-by-side
so you can subjectively compare output quality.

Modes:
  --live       Call the real LLM (requires OPENAI_API_KEY).
  --dry-run    Skip LLM calls; write placeholder outputs so you can
               verify the pipeline end-to-end without spending tokens.

Usage:
    # Live run (all variants in a config):
    PYTHONPATH=. python3 scripts/compare_prompts.py \\
        --config scripts/prompt_variants/chart_analysis.yaml

    # Dry run (no API key needed):
    PYTHONPATH=. python3 scripts/compare_prompts.py \\
        --config scripts/prompt_variants/chart_analysis.yaml --dry-run

    # Override the question for QA configs:
    PYTHONPATH=. python3 scripts/compare_prompts.py \\
        --config scripts/prompt_variants/qa.yaml \\
        --question "Is the stock overbought based on RSI?"

    # Run only specific variants:
    PYTHONPATH=. python3 scripts/compare_prompts.py \\
        --config scripts/prompt_variants/chart_analysis.yaml \\
        --variants current concise

Results are written to:
    scripts/eval_results/comparisons/<config-name>/<timestamp>/
        comparison.md   — side-by-side Markdown for human review
        results.json    — machine-readable outputs + metadata
        <variant>.md    — individual response files
"""

from __future__ import annotations

import argparse
import json
import logging
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

_backend_dir = Path(__file__).resolve().parent.parent
load_dotenv(_backend_dir / ".env.local")
load_dotenv(_backend_dir / ".env")

import numpy as np
import pandas as pd
import yaml

from src.core.ai.context_builder import prepare_market_context

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

RESULTS_BASE = Path(__file__).resolve().parent / "eval_results" / "comparisons"


def _build_synthetic_ohlcv(bars: int = 50) -> pd.DataFrame:
    """Deterministic OHLCV DataFrame matching the conftest.py pattern."""
    np.random.seed(42)
    base = 100.0
    close = base + np.cumsum(np.random.randn(bars) * 0.5)
    high = close + np.abs(np.random.randn(bars) * 0.3) + 0.1
    low = close - np.abs(np.random.randn(bars) * 0.3) - 0.1
    open_ = close + np.random.randn(bars) * 0.2
    volume = np.random.randint(1000, 10000, bars).astype(float)
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=pd.date_range("2024-01-01", periods=bars, freq="D"),
    )


def _call_llm(
    system_prompt: str,
    user_prompt: str,
    *,
    dry_run: bool = False,
) -> tuple[str, float]:
    """Send a single chat completion and return (response_text, latency_seconds)."""
    if dry_run:
        return (
            f"[DRY RUN] This is a placeholder response.\n\n"
            f"System prompt ({len(system_prompt)} chars) and user prompt "
            f"({len(user_prompt)} chars) would be sent to the LLM.",
            0.0,
        )

    from config import settings
    from src.core.ai.llm_client import create_llm_client

    llm = create_llm_client()
    start = time.monotonic()
    response = llm.chat(system_prompt, user_prompt)
    elapsed = time.monotonic() - start
    logger.info(
        "LLM responded in %.1fs (%d chars, model=%s)",
        elapsed,
        len(response),
        settings.AI_STANDARD_MODEL,
    )
    return response, elapsed


def _load_config(path: Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def run_comparison(
    config_path: Path,
    *,
    dry_run: bool = False,
    question_override: str | None = None,
    variant_filter: list[str] | None = None,
) -> Path:
    """Execute a full A/B comparison run and return the output directory."""
    config = _load_config(config_path)
    config_name = config_path.stem
    prompt_type: str = config.get("prompt_type", "unknown")
    baseline_key: str = config.get("baseline", "")
    variants: dict[str, Any] = config.get("variants", {})

    if variant_filter:
        variants = {k: v for k, v in variants.items() if k in variant_filter}
        if not variants:
            raise ValueError(f"No matching variants after filter: {variant_filter}")

    ts = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    run_dir = RESULTS_BASE / config_name / ts
    run_dir.mkdir(parents=True, exist_ok=True)

    df = _build_synthetic_ohlcv()
    context = prepare_market_context(df, "AAPL", "1d")

    if prompt_type == "qa":
        question = question_override or config.get("question", "What is the current trend?")
        user_prompt = f"{context}\n\n---\nUser Question: {question}"
    else:
        user_prompt = context

    results: list[dict[str, Any]] = []

    for key, variant in variants.items():
        label: str = variant.get("label", key)
        system_prompt: str = variant["text"]
        is_baseline = key == baseline_key

        logger.info("Running variant: %s%s", label, " (baseline)" if is_baseline else "")

        response_text, latency = _call_llm(
            system_prompt,
            user_prompt,
            dry_run=dry_run,
        )

        variant_md_path = run_dir / f"{key}.md"
        variant_md_path.write_text(response_text, encoding="utf-8")

        results.append(
            {
                "key": key,
                "label": label,
                "is_baseline": is_baseline,
                "system_prompt_chars": len(system_prompt),
                "system_prompt_words": len(system_prompt.split()),
                "response_chars": len(response_text),
                "response_words": len(response_text.split()),
                "latency_seconds": round(latency, 2),
                "response_file": f"{key}.md",
            }
        )

    comparison_md = _build_comparison_md(config_name, prompt_type, results, run_dir)
    md_path = run_dir / "comparison.md"
    md_path.write_text(comparison_md, encoding="utf-8")

    meta: dict[str, Any] = {
        "config": config_name,
        "prompt_type": prompt_type,
        "baseline": baseline_key,
        "timestamp": ts,
        "dry_run": dry_run,
        "symbol": "AAPL",
        "timeframe": "1d",
        "bars": len(df),
        "context_chars": len(context),
        "results": results,
    }
    if prompt_type == "qa":
        meta["question"] = question_override or config.get("question", "")

    json_path = run_dir / "results.json"
    json_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    logger.info("Comparison written to %s", run_dir)
    return run_dir


def _build_comparison_md(
    config_name: str,
    prompt_type: str,
    results: list[dict[str, Any]],
    run_dir: Path,
) -> str:
    lines: list[str] = []
    ts = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    lines.append(f"# Prompt Comparison: {config_name}\n")
    lines.append(f"Generated: {ts}  ")
    lines.append(f"Type: {prompt_type}  ")
    lines.append("Data: AAPL 1d (50 bars, synthetic)\n")

    lines.append("## Summary Table\n")
    lines.append("| Variant | Baseline | Prompt Words | Response Words | Response Chars | Latency |")
    lines.append("|---------|:--------:|-------------:|---------------:|---------------:|--------:|")
    for r in results:
        bl = "\u2705" if r["is_baseline"] else ""
        lat = f"{r['latency_seconds']:.1f}s" if r["latency_seconds"] > 0 else "—"
        lines.append(
            f"| {r['label']} | {bl} | {r['system_prompt_words']} "
            f"| {r['response_words']} | {r['response_chars']} | {lat} |"
        )

    lines.append("\n---\n")

    for r in results:
        response_path = run_dir / r["response_file"]
        response_text = response_path.read_text(encoding="utf-8")
        bl_tag = " (BASELINE)" if r["is_baseline"] else ""
        lines.append(f"## {r['label']}{bl_tag}\n")
        lines.append(f"**Prompt**: {r['system_prompt_words']} words / {r['system_prompt_chars']} chars  ")
        lines.append(f"**Response**: {r['response_words']} words / {r['response_chars']} chars  ")
        if r["latency_seconds"] > 0:
            lines.append(f"**Latency**: {r['latency_seconds']:.1f}s\n")
        else:
            lines.append("")
        lines.append(response_text)
        lines.append("\n---\n")

    lines.append("## How to evaluate\n")
    lines.append("Read each variant's output above and rate them on:\n")
    lines.append("1. **Accuracy** — Does it reference actual numbers from the data?")
    lines.append("2. **Clarity** — Is the analysis easy to understand?")
    lines.append("3. **Actionability** — Does it give you useful trading context?")
    lines.append("4. **Tone** — Is the language appropriate for your audience?")
    lines.append("5. **Length** — Is it the right level of detail?\n")
    lines.append("Pick the variant you prefer, then update the production prompt accordingly.")

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run prompt A/B comparisons against LLM outputs.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        required=True,
        help="Path to a YAML variant config (e.g. scripts/prompt_variants/chart_analysis.yaml)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Skip LLM calls; write placeholder outputs for pipeline validation.",
    )
    parser.add_argument(
        "--question",
        type=str,
        default=None,
        help="Override the question for QA-type configs.",
    )
    parser.add_argument(
        "--variants",
        nargs="*",
        default=None,
        help="Run only these variant keys (space-separated). Default: all.",
    )

    args = parser.parse_args()
    run_dir = run_comparison(
        config_path=args.config,
        dry_run=args.dry_run,
        question_override=args.question,
        variant_filter=args.variants,
    )

    comparison_path = run_dir / "comparison.md"
    print("\n" + comparison_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
