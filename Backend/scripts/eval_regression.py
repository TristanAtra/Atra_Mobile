#!/usr/bin/env python3
"""
Regression testing script for AI analysis quality.

Runs a fixed set of symbols through the LLM analysis pipeline and compares
results against saved baselines. Detects quality regressions when models or
prompts change.

Usage (from Backend/):
    # Save new baselines
    python scripts/eval_regression.py --save-baseline

    # Run regression check (CI-friendly — exits 1 on regression)
    python scripts/eval_regression.py

    # Custom symbols / variant
    python scripts/eval_regression.py --symbols AAPL,MSFT --variant v2
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

try:
    from dotenv import load_dotenv

    load_dotenv(BACKEND_DIR / ".env.local")
    load_dotenv(BACKEND_DIR / ".env")
except ImportError:
    pass

import pandas as pd

from config import settings
from src.core.ai.context_builder import prepare_market_context
from src.core.ai.prompts import ANALYSIS_VARIANTS, get_analysis_prompt

EXPECTED_SECTIONS = ["## Trend", "## Momentum", "## Volatility", "## Key Levels", "## Bias"]
HISTORICAL_DATA_DIR = BACKEND_DIR / "historical_data"
DEFAULT_BASELINE_DIR = BACKEND_DIR / "eval_results" / "baselines"


# ------------------------------------------------------------------
# Scoring helpers
# ------------------------------------------------------------------


def _count_numbers(text: str) -> int:
    """Count numeric tokens (integers and decimals) in text."""
    return len(re.findall(r"\b\d+(?:\.\d+)?%?\b", text))


def _count_sections(text: str) -> int:
    """Count H2 markdown headings."""
    return len(re.findall(r"^## .+", text, re.MULTILINE))


def _has_all_sections(text: str) -> bool:
    """Check whether output contains all five expected headings."""
    return all(section in text for section in EXPECTED_SECTIONS)


def _frontend_parse_ok(text: str) -> bool:
    """Basic structural check: has markdown headings and non-trivial length."""
    if len(text.strip()) < 50:
        return False
    return _count_sections(text) >= 3


def score_output(text: str) -> dict:
    """Compute quality scores for an analysis output."""
    return {
        "has_all_sections": _has_all_sections(text),
        "number_count": _count_numbers(text),
        "word_count": len(text.split()),
        "section_count": _count_sections(text),
        "frontend_parse_ok": _frontend_parse_ok(text),
    }


# ------------------------------------------------------------------
# Symbol discovery
# ------------------------------------------------------------------


def discover_symbols(limit: int = 5) -> list[str]:
    """Auto-discover symbols from historical_data/ that have 1d data."""
    found: list[str] = []
    if not HISTORICAL_DATA_DIR.exists():
        return found
    for entry in sorted(HISTORICAL_DATA_DIR.iterdir()):
        if entry.is_dir() and (entry / "1d.parquet").exists():
            found.append(entry.name)
            if len(found) >= limit:
                break
    return found


def _load_parquet(symbol_dir: str, timeframe: str) -> pd.DataFrame | None:
    """Load a parquet file from historical_data/<symbol_dir>/<tf>.parquet."""
    tf_file = timeframe.replace(" ", "")
    path = HISTORICAL_DATA_DIR / symbol_dir / f"{tf_file}.parquet"
    if not path.exists():
        return None
    try:
        return pd.read_parquet(path)
    except (OSError, ValueError) as exc:
        print(f"  WARNING: could not read {path}: {exc}")
        return None


# ------------------------------------------------------------------
# Core logic
# ------------------------------------------------------------------


def run_single(
    symbol_dir: str,
    timeframe: str,
    variant: str,
    model: str,
) -> dict:
    """Run LLM analysis for one symbol and return baseline-format dict."""
    from src.core.ai.llm_client import create_llm_client

    df = _load_parquet(symbol_dir, timeframe)
    if df is None or df.empty:
        return {
            "symbol": symbol_dir,
            "timeframe": timeframe,
            "prompt_variant": variant,
            "model": model,
            "timestamp": datetime.now(UTC).isoformat(),
            "scores": score_output(""),
            "output_md": "",
            "error": f"No data for {symbol_dir}/{timeframe}",
        }

    display_symbol = symbol_dir.split(".")[0] if "." in symbol_dir else symbol_dir
    context = prepare_market_context(df, display_symbol, timeframe)

    prompt = get_analysis_prompt(variant)
    client = create_llm_client()

    t0 = time.monotonic()
    try:
        output = client.chat(prompt, context)
        elapsed_ms = int((time.monotonic() - t0) * 1000)
        error = None
    except Exception as exc:
        output = ""
        elapsed_ms = int((time.monotonic() - t0) * 1000)
        error = str(exc)

    scores = score_output(output)

    return {
        "symbol": symbol_dir,
        "timeframe": timeframe,
        "prompt_variant": variant,
        "model": model,
        "timestamp": datetime.now(UTC).isoformat(),
        "response_time_ms": elapsed_ms,
        "scores": scores,
        "output_md": output,
        "error": error,
    }


# ------------------------------------------------------------------
# Comparison
# ------------------------------------------------------------------

_REGRESSION = "REGRESSION"
_WARNING = "WARNING"
_OK = "OK"


def compare(baseline: dict, current: dict) -> list[tuple[str, str, str]]:
    """Compare baseline scores to current scores. Returns list of (level, metric, message)."""
    issues: list[tuple[str, str, str]] = []
    bs = baseline["scores"]
    cs = current["scores"]

    if bs.get("has_all_sections") and not cs.get("has_all_sections"):
        issues.append((_REGRESSION, "has_all_sections", "Was True, now False"))

    if bs.get("frontend_parse_ok") and not cs.get("frontend_parse_ok"):
        issues.append((_REGRESSION, "frontend_parse_ok", "Was True, now False"))

    b_nums = bs.get("number_count", 0)
    c_nums = cs.get("number_count", 0)
    if b_nums > 0 and c_nums < b_nums * 0.7:
        issues.append(
            (
                _REGRESSION,
                "number_count",
                f"Dropped by >{30}%: {b_nums} -> {c_nums}",
            )
        )

    b_words = bs.get("word_count", 0)
    c_words = cs.get("word_count", 0)
    if b_words > 0:
        if c_words < b_words * 0.5:
            issues.append(
                (
                    _WARNING,
                    "word_count",
                    f"Dropped by >50%: {b_words} -> {c_words}",
                )
            )
        elif c_words > b_words * 2.0:
            issues.append(
                (
                    _WARNING,
                    "word_count",
                    f"Increased by >100%: {b_words} -> {c_words}",
                )
            )

    return issues


# ------------------------------------------------------------------
# CLI modes
# ------------------------------------------------------------------


def save_baseline(
    symbols: list[str],
    timeframe: str,
    variant: str,
    baseline_dir: Path,
) -> None:
    """Generate and save baselines for each symbol."""
    baseline_dir.mkdir(parents=True, exist_ok=True)
    model = settings.AI_STANDARD_MODEL

    for sym in symbols:
        print(f"  [{sym}] Running analysis (variant={variant}, model={model}) ...")
        result = run_single(sym, timeframe, variant, model)
        if result.get("error"):
            print(f"  [{sym}] ERROR: {result['error']}")
        else:
            sc = result["scores"]
            print(
                f"  [{sym}] OK — sections={sc['section_count']}, "
                f"words={sc['word_count']}, numbers={sc['number_count']}, "
                f"time={result.get('response_time_ms', '?')}ms"
            )

        out_path = baseline_dir / f"{sym}.json"
        with open(out_path, "w") as f:
            json.dump(result, f, indent=2)
        print(f"  [{sym}] Saved -> {out_path}")

    print(f"\nBaselines saved to {baseline_dir}")


def run_regression(
    symbols: list[str],
    timeframe: str,
    variant: str,
    baseline_dir: Path,
) -> int:
    """Run regression checks and return exit code (0 = pass, 1 = fail)."""
    if not baseline_dir.exists():
        print(f"ERROR: Baseline directory not found: {baseline_dir}")
        print("Run with --save-baseline first.")
        return 1

    model = settings.AI_STANDARD_MODEL
    regressions: list[str] = []
    warnings: list[str] = []

    baselines = list(baseline_dir.glob("*.json"))
    if not baselines:
        print(f"ERROR: No baseline files in {baseline_dir}")
        return 1

    baseline_symbols = {p.stem for p in baselines}
    if symbols:
        run_symbols = [s for s in symbols if s in baseline_symbols]
        skipped = [s for s in symbols if s not in baseline_symbols]
        if skipped:
            print(f"  WARNING: No baselines for: {', '.join(skipped)}")
    else:
        run_symbols = sorted(baseline_symbols)

    if not run_symbols:
        print("ERROR: No symbols to test.")
        return 1

    print(f"Running regression for {len(run_symbols)} symbols (variant={variant}, model={model})\n")

    for sym in run_symbols:
        bl_path = baseline_dir / f"{sym}.json"
        with open(bl_path) as f:
            baseline = json.load(f)

        print(f"  [{sym}] Running analysis ...")
        current = run_single(sym, timeframe, variant, model)

        if current.get("error"):
            regressions.append(f"[{sym}] ERROR during analysis: {current['error']}")
            print(f"  [{sym}] ERROR: {current['error']}")
            continue

        issues = compare(baseline, current)
        if not issues:
            sc = current["scores"]
            print(
                f"  [{sym}] PASS — sections={sc['section_count']}, "
                f"words={sc['word_count']}, numbers={sc['number_count']}"
            )
        else:
            for level, metric, msg in issues:
                line = f"[{sym}] {level}: {metric} — {msg}"
                if level == _REGRESSION:
                    regressions.append(line)
                    print(f"  {line}")
                else:
                    warnings.append(line)
                    print(f"  {line}")

    # Summary
    print("\n" + "=" * 60)
    print("REGRESSION REPORT")
    print("=" * 60)

    if warnings:
        print(f"\nWarnings ({len(warnings)}):")
        for w in warnings:
            print(f"  ⚠  {w}")

    if regressions:
        print(f"\nREGRESSIONS ({len(regressions)}):")
        for r in regressions:
            print(f"  ✗  {r}")
        print(f"\nRESULT: FAIL ({len(regressions)} regressions)")
        return 1

    print(f"\nRESULT: PASS ({len(run_symbols)} symbols, {len(warnings)} warnings)")
    return 0


# ------------------------------------------------------------------
# Entry point
# ------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description="AI analysis regression testing",
    )
    parser.add_argument(
        "--save-baseline",
        action="store_true",
        help="Generate and save baseline results",
    )
    parser.add_argument(
        "--symbols",
        type=str,
        default="",
        help="Comma-separated symbol dirs (default: auto-discover from historical_data/)",
    )
    parser.add_argument(
        "--timeframe",
        type=str,
        default="1d",
        help="Timeframe to test (default: 1d)",
    )
    parser.add_argument(
        "--baseline-dir",
        type=str,
        default=str(DEFAULT_BASELINE_DIR),
        help="Directory for baseline JSON files",
    )
    parser.add_argument(
        "--variant",
        type=str,
        default=settings.AI_PROMPT_VERSION,
        help=f"Prompt variant (default: {settings.AI_PROMPT_VERSION}). "
        f"Available: {', '.join(ANALYSIS_VARIANTS.keys())}",
    )
    args = parser.parse_args()

    if not settings.OPENAI_API_KEY:
        print("ERROR: OPENAI_API_KEY is required. Set it in .env.local or environment.")
        sys.exit(1)

    if args.variant not in ANALYSIS_VARIANTS:
        print(f"ERROR: Unknown variant '{args.variant}'. Available: {', '.join(ANALYSIS_VARIANTS.keys())}")
        sys.exit(1)

    symbols = [s.strip() for s in args.symbols.split(",") if s.strip()] if args.symbols else discover_symbols()

    if not symbols:
        print("ERROR: No symbols found. Provide --symbols or ensure historical_data/ has data.")
        sys.exit(1)

    baseline_dir = Path(args.baseline_dir)

    print(f"Symbols: {', '.join(symbols)}")
    print(f"Timeframe: {args.timeframe}")
    print(f"Variant: {args.variant}")
    print(f"Model: {settings.AI_STANDARD_MODEL}")
    print(f"Baseline dir: {baseline_dir}\n")

    if args.save_baseline:
        save_baseline(symbols, args.timeframe, args.variant, baseline_dir)
    else:
        exit_code = run_regression(symbols, args.timeframe, args.variant, baseline_dir)
        sys.exit(exit_code)


if __name__ == "__main__":
    main()
