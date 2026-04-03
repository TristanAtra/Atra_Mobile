#!/usr/bin/env python3
"""
Model comparison evaluation script.

Compares outputs from different OpenAI models for the same prompt+context
and validates each output using the output validator.

Usage:
    python scripts/eval_models.py
    python scripts/eval_models.py --models gpt-4o-mini,gpt-4o --symbols AAPL,MSFT
    python scripts/eval_models.py --prompt-variant v3 --output-dir eval_results/models/
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import openai
import pandas as pd

from config import settings
from src.core.ai.context_builder import prepare_market_context
from src.core.ai.output_validator import validate_analysis
from src.core.ai.prompts import get_analysis_prompt


def discover_symbols() -> list[str]:
    """Auto-discover symbols from parquet files in historical_data/."""
    data_dir = settings.HISTORICAL_DATA_DIR
    if not data_dir.exists():
        return ["AAPL"]
    symbols = set()
    for f in data_dir.glob("*.parquet"):
        parts = f.stem.split("_")
        if parts:
            symbols.add(parts[0])
    return sorted(symbols) if symbols else ["AAPL"]


def load_data(symbol: str, timeframe: str = "1d") -> pd.DataFrame | None:
    """Load parquet data for the given symbol and timeframe."""
    data_dir = settings.HISTORICAL_DATA_DIR
    pattern = f"{symbol}_{timeframe}*.parquet"
    files = list(data_dir.glob(pattern))

    if not files:
        pattern_any = f"{symbol}_*.parquet"
        files = list(data_dir.glob(pattern_any))

    if not files:
        return None

    return pd.read_parquet(files[0])


def call_model(
    client: openai.OpenAI,
    model: str,
    system_prompt: str,
    context: str,
) -> str:
    """Send the analysis prompt to a specific model and return the response."""
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": context},
        ],
        temperature=0.3,
    )
    return response.choices[0].message.content or ""


def run_evaluation(
    models: list[str],
    symbols: list[str],
    prompt_variant: str,
    output_dir: Path,
) -> None:
    """Run the model comparison evaluation."""
    api_key = os.environ.get("OPENAI_API_KEY", settings.OPENAI_API_KEY)
    if not api_key:
        print("ERROR: OPENAI_API_KEY is required. Set it in your environment.")
        sys.exit(1)

    client = openai.OpenAI(api_key=api_key)
    system_prompt = get_analysis_prompt(prompt_variant)
    output_dir.mkdir(parents=True, exist_ok=True)

    all_results: list[dict[str, object]] = []

    for symbol in symbols:
        df = load_data(symbol)
        if df is None or df.empty:
            print(f"  SKIP {symbol}: no data available")
            continue

        context = prepare_market_context(df, symbol, "1d")
        print(f"\n{'=' * 60}")
        print(f"Symbol: {symbol} | Context length: {len(context)} chars")
        print(f"{'=' * 60}")

        for model in models:
            print(f"\n  Model: {model}")
            try:
                output = call_model(client, model, system_prompt, context)
            except (openai.APIConnectionError, openai.APIError) as exc:
                print(f"    ERROR: {exc}")
                all_results.append(
                    {
                        "symbol": symbol,
                        "model": model,
                        "error": str(exc),
                    }
                )
                continue

            validation = validate_analysis(output, context)

            raw_path = output_dir / f"{symbol}_{model.replace('/', '_')}_output.md"
            raw_path.write_text(output, encoding="utf-8")

            result_entry = {
                "symbol": symbol,
                "model": model,
                "prompt_variant": prompt_variant,
                "score": validation.score,
                "has_all_sections": validation.has_all_sections,
                "missing_sections": validation.missing_sections,
                "extra_sections": validation.extra_sections,
                "number_count": validation.number_count,
                "word_count": validation.word_count,
                "hallucination_count": len(validation.hallucination_suspects),
                "hallucination_suspects": validation.hallucination_suspects[:5],
                "frontend_parse_ok": validation.frontend_parse_ok,
            }
            all_results.append(result_entry)

            print(f"    Score:        {validation.score:.0f}/100")
            print(f"    Sections OK:  {validation.has_all_sections}")
            print(f"    Numbers:      {validation.number_count}")
            print(f"    Hallucinations: {len(validation.hallucination_suspects)}")
            print(f"    Words:        {validation.word_count}")
            print(f"    Frontend OK:  {validation.frontend_parse_ok}")

    results_path = output_dir / "results.json"
    results_path.write_text(
        json.dumps(all_results, indent=2, default=str),
        encoding="utf-8",
    )

    _print_summary(all_results, models)

    summary_path = output_dir / "summary.json"
    summary_path.write_text(
        json.dumps(_build_summary(all_results, models), indent=2, default=str),
        encoding="utf-8",
    )

    print(f"\nResults saved to {output_dir}/")


def _build_summary(
    results: list[dict[str, object]],
    models: list[str],
) -> dict[str, object]:
    """Build a per-model summary dict."""
    summary: dict[str, object] = {"timestamp": datetime.now(datetime.UTC).isoformat()}
    for model in models:
        model_results = [r for r in results if r.get("model") == model and "error" not in r]
        if not model_results:
            continue
        n = len(model_results)
        avg_score = sum(float(r["score"]) for r in model_results) / n  # type: ignore[arg-type]
        avg_numbers = sum(int(r["number_count"]) for r in model_results) / n  # type: ignore[arg-type]
        hallucination_rate = (
            sum(1 for r in model_results if int(r["hallucination_count"]) > 0) / n  # type: ignore[arg-type]
        )
        section_compliance = sum(1 for r in model_results if r["has_all_sections"]) / n

        summary[model] = {
            "evaluations": n,
            "avg_score": round(avg_score, 1),
            "hallucination_rate": round(hallucination_rate, 3),
            "section_compliance": round(section_compliance, 3),
            "avg_number_density": round(avg_numbers, 1),
        }
    return summary


def _print_summary(results: list[dict[str, object]], models: list[str]) -> None:
    """Print a human-readable comparison table to stdout."""
    summary = _build_summary(results, models)

    print(f"\n{'=' * 60}")
    print("MODEL COMPARISON SUMMARY")
    print(f"{'=' * 60}")
    print(f"{'Model':<20} {'Score':>8} {'Halluc%':>10} {'Sections%':>12} {'Avg#':>8}")
    print("-" * 60)
    for model in models:
        stats = summary.get(model)
        if stats is None or not isinstance(stats, dict):
            print(f"{model:<20} {'(no data)':>8}")
            continue
        print(
            f"{model:<20} "
            f"{stats['avg_score']:>8.1f} "
            f"{stats['hallucination_rate'] * 100:>9.1f}% "
            f"{stats['section_compliance'] * 100:>11.1f}% "
            f"{stats['avg_number_density']:>8.1f}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare LLM models on analysis quality")
    parser.add_argument(
        "--models",
        default="gpt-4o-mini,gpt-4o",
        help="Comma-separated model names (default: gpt-4o-mini,gpt-4o)",
    )
    parser.add_argument(
        "--symbols",
        default="",
        help="Comma-separated symbols (default: auto-discover from historical_data/)",
    )
    parser.add_argument(
        "--prompt-variant",
        default="v2",
        help="Prompt variant to use: v1, v2, v3 (default: v2)",
    )
    parser.add_argument(
        "--output-dir",
        default="eval_results/models/",
        help="Directory for output files (default: eval_results/models/)",
    )
    args = parser.parse_args()

    models = [m.strip() for m in args.models.split(",") if m.strip()]
    symbols = [s.strip() for s in args.symbols.split(",") if s.strip()] if args.symbols else discover_symbols()

    print(f"Models:  {models}")
    print(f"Symbols: {symbols}")
    print(f"Prompt:  {args.prompt_variant}")

    run_evaluation(
        models=models,
        symbols=symbols,
        prompt_variant=args.prompt_variant,
        output_dir=Path(args.output_dir),
    )


if __name__ == "__main__":
    main()
