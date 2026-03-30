"""
Prompt evaluation harness for AI analysis variants.

Loads real market data from historical_data/, builds context via
prepare_market_context(), calls OpenAI with each prompt variant,
scores the outputs, and writes a summary comparison table.

Usage:
    python3 scripts/eval_prompts.py
    python3 scripts/eval_prompts.py --symbols AAPL.US,TSLA.US --variants v1,v2
    python3 scripts/eval_prompts.py --timeframe 1h --output-dir my_results/
"""

from __future__ import annotations

import argparse
import logging
import os
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
from openai import OpenAI

from src.core.ai.context_builder import prepare_market_context
from src.core.ai.prompts import ANALYSIS_VARIANTS, get_analysis_prompt

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

EXPECTED_HEADINGS = {"Trend", "Momentum", "Volatility", "Key Levels", "Bias"}
HISTORICAL_DATA_DIR = Path("historical_data")


def discover_symbols(max_symbols: int = 5) -> list[str]:
    """Auto-discover symbols from the historical_data/ directory."""
    if not HISTORICAL_DATA_DIR.exists():
        logger.error("historical_data/ directory not found")
        return []
    symbols = sorted(
        d.name for d in HISTORICAL_DATA_DIR.iterdir() if d.is_dir()
    )
    return symbols[:max_symbols]


def load_parquet(symbol: str, timeframe: str) -> pd.DataFrame | None:
    """Load a Parquet file for the given symbol and timeframe."""
    path = HISTORICAL_DATA_DIR / symbol / f"{timeframe}.parquet"
    if not path.exists():
        logger.warning("Parquet not found: %s", path)
        return None
    df = pd.read_parquet(path)
    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.set_index("timestamp")
    return df


def call_llm(client: OpenAI, model: str, system_prompt: str, user_prompt: str) -> str:
    """Call the OpenAI API and return the response text."""
    response = client.chat.completions.create(
        model=model,
        temperature=0.3,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    return response.choices[0].message.content or ""


def score_output(text: str) -> dict[str, object]:
    """Score an LLM output against quality criteria."""
    headings_found = set(re.findall(r"^##\s+(.+)$", text, re.MULTILINE))
    matching_headings = headings_found & EXPECTED_HEADINGS

    return {
        "has_all_sections": matching_headings == EXPECTED_HEADINGS,
        "section_count": len(headings_found),
        "number_count": len(re.findall(r"\d+\.\d+", text)),
        "word_count": len(text.split()),
        "frontend_parse_ok": _simulate_frontend_parse(text),
    }


def _simulate_frontend_parse(text: str) -> bool:
    """Check whether splitting on ## headings yields all 5 expected sections."""
    sections = re.split(r"^##\s+", text, flags=re.MULTILINE)
    found: set[str] = set()
    for section in sections:
        first_line = section.strip().split("\n", 1)[0].strip()
        for heading in EXPECTED_HEADINGS:
            if first_line.lower().startswith(heading.lower()):
                found.add(heading)
    return found == EXPECTED_HEADINGS


def write_summary(
    results: list[dict[str, object]],
    output_dir: Path,
) -> None:
    """Write a Markdown summary table comparing all (symbol, variant) runs."""
    summary_path = output_dir / "summary.md"

    lines = [
        "# Prompt Evaluation Summary",
        "",
        f"Run: {output_dir.name}",
        "",
        "| Symbol | Variant | Sections | All 5? | Numbers | Words | FE Parse |",
        "|--------|---------|----------|--------|---------|-------|----------|",
    ]
    for r in results:
        check = "Yes" if r["has_all_sections"] else "No"
        fe = "OK" if r["frontend_parse_ok"] else "FAIL"
        lines.append(
            f"| {r['symbol']} | {r['variant']} | {r['section_count']} | "
            f"{check} | {r['number_count']} | {r['word_count']} | {fe} |"
        )

    lines.append("")
    summary_path.write_text("\n".join(lines), encoding="utf-8")
    logger.info("Summary written to %s", summary_path)


def run_evaluation(
    symbols: list[str],
    timeframe: str,
    variants: list[str],
    output_dir: str,
) -> None:
    """Run the full evaluation pipeline."""
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        logger.error("OPENAI_API_KEY environment variable is required")
        sys.exit(1)

    client = OpenAI(api_key=api_key)
    model = (
        os.environ.get("AI_STANDARD_MODEL")
        or os.environ.get("AI_MODEL")
        or "gpt-4o-mini"
    )

    timestamp = datetime.now(tz=UTC).strftime("%Y%m%d_%H%M%S")
    run_dir = Path(output_dir) / timestamp
    all_results: list[dict[str, object]] = []

    for symbol in symbols:
        df = load_parquet(symbol, timeframe)
        if df is None or df.empty:
            logger.warning("Skipping %s — no data for timeframe %s", symbol, timeframe)
            continue

        context = prepare_market_context(df, symbol, timeframe)
        symbol_dir = run_dir / symbol
        symbol_dir.mkdir(parents=True, exist_ok=True)

        for variant in variants:
            if variant not in ANALYSIS_VARIANTS:
                logger.warning("Unknown variant %r, skipping", variant)
                continue

            system_prompt = get_analysis_prompt(variant)
            logger.info("Running %s / %s ...", symbol, variant)

            try:
                output = call_llm(client, model, system_prompt, context)
            except Exception:
                logger.exception("LLM call failed for %s/%s", symbol, variant)
                continue

            out_path = symbol_dir / f"{variant}.md"
            out_path.write_text(output, encoding="utf-8")
            logger.info("Saved output to %s", out_path)

            scores = score_output(output)
            scores["symbol"] = symbol
            scores["variant"] = variant
            all_results.append(scores)

    if all_results:
        write_summary(all_results, run_dir)
    else:
        logger.warning("No results to summarize")


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Evaluate AI analysis prompt variants")
    parser.add_argument(
        "--symbols",
        type=str,
        default=None,
        help="Comma-separated symbol list (default: auto-discover 3-5 from historical_data/)",
    )
    parser.add_argument(
        "--timeframe",
        type=str,
        default="1d",
        help="Timeframe to load (default: 1d)",
    )
    parser.add_argument(
        "--variants",
        type=str,
        default="v1,v2,v3",
        help="Comma-separated prompt variants (default: v1,v2,v3)",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="eval_results/",
        help="Base directory for evaluation outputs (default: eval_results/)",
    )
    args = parser.parse_args()

    if args.symbols:
        symbols = [s.strip() for s in args.symbols.split(",")]
    else:
        symbols = discover_symbols(max_symbols=5)
        if not symbols:
            logger.error("No symbols found in historical_data/")
            sys.exit(1)
        logger.info("Auto-discovered symbols: %s", symbols)

    variants = [v.strip() for v in args.variants.split(",")]

    run_evaluation(symbols, args.timeframe, variants, args.output_dir)


if __name__ == "__main__":
    main()
