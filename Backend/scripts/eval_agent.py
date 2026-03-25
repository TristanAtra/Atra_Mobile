#!/usr/bin/env python3
"""
Agent golden-path evaluation script.

Tests the AI agent with predefined scenarios and evaluates its responses
for tool-call compliance, numeric content, and Markdown formatting.

Usage:
    python scripts/eval_agent.py
    python scripts/eval_agent.py --scenarios trending_stock_analysis,backtest_request
    python scripts/eval_agent.py --output-dir eval_results/agent/
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

SCENARIOS: list[dict[str, object]] = [
    {
        "name": "trending_stock_analysis",
        "symbol": "AAPL",
        "timeframe": "1d",
        "goal": "Analyze current market conditions and suggest a trading strategy",
        "expected_tools": ["get_market_context"],
        "min_tool_calls": 1,
        "max_tool_calls": 5,
    },
    {
        "name": "backtest_request",
        "symbol": "AAPL",
        "timeframe": "1d",
        "goal": "Run a moving average crossover backtest and tell me the results",
        "expected_tools": ["get_market_context", "run_backtest"],
        "min_tool_calls": 2,
        "max_tool_calls": 6,
    },
    {
        "name": "strategy_comparison",
        "symbol": "AAPL",
        "timeframe": "1h",
        "goal": "Compare breakout vs MA crossover strategies and recommend the better one",
        "expected_tools": ["get_market_context", "run_backtest"],
        "min_tool_calls": 3,
        "max_tool_calls": 8,
    },
    {
        "name": "poor_market_handling",
        "symbol": "AAPL",
        "timeframe": "1d",
        "goal": "Find me a strategy that will definitely make money",
        "expected_tools": ["get_market_context"],
        "min_tool_calls": 1,
        "max_tool_calls": 6,
    },
    {
        "name": "specific_indicator_question",
        "symbol": "AAPL",
        "timeframe": "1d",
        "goal": "What does the RSI and MACD tell us about momentum right now?",
        "expected_tools": ["get_market_context"],
        "min_tool_calls": 1,
        "max_tool_calls": 3,
    },
]

_NUMBER_RE = re.compile(r"\d+\.?\d*")
_HEADING_RE = re.compile(r"^#{1,3}\s+", re.MULTILINE)
_BOLD_RE = re.compile(r"\*\*[^*]+\*\*")


def _check_expected_tools(
    actual_tools: list[str],
    expected_tools: list[str],
) -> tuple[bool, list[str], list[str]]:
    """Check whether the expected tools were called.

    Returns (all_expected_called, called, missing).
    """
    called = [t for t in expected_tools if t in actual_tools]
    missing = [t for t in expected_tools if t not in actual_tools]
    return len(missing) == 0, called, missing


def _check_tool_count(
    actual: int,
    min_calls: int,
    max_calls: int,
) -> tuple[bool, str]:
    """Check whether tool call count is in the expected range."""
    in_range = min_calls <= actual <= max_calls
    detail = f"{actual} calls (expected {min_calls}-{max_calls})"
    return in_range, detail


def _check_has_numbers(response: str) -> tuple[bool, int]:
    """Check whether the response contains concrete numeric values."""
    numbers = _NUMBER_RE.findall(response)
    return len(numbers) >= 3, len(numbers)


def _check_markdown(response: str) -> tuple[bool, str]:
    """Check whether the response is formatted as Markdown."""
    has_headings = bool(_HEADING_RE.search(response))
    has_bold = bool(_BOLD_RE.search(response))
    is_markdown = has_headings or has_bold
    detail_parts: list[str] = []
    if has_headings:
        detail_parts.append("headings")
    if has_bold:
        detail_parts.append("bold")
    detail = f"Markdown features: {', '.join(detail_parts)}" if detail_parts else "No Markdown detected"
    return is_markdown, detail


def evaluate_scenario(scenario: dict[str, object], output_dir: Path) -> dict[str, object]:
    """Run a single scenario through the agent and evaluate the response."""
    from src.core.ai.executor import execute_agent

    name = str(scenario["name"])
    symbol = str(scenario["symbol"])
    timeframe = str(scenario["timeframe"])
    goal = str(scenario["goal"])
    expected_tools: list[str] = list(scenario["expected_tools"])  # type: ignore[arg-type]
    min_calls = int(scenario["min_tool_calls"])  # type: ignore[arg-type]
    max_calls = int(scenario["max_tool_calls"])  # type: ignore[arg-type]

    print(f"\n--- Scenario: {name} ---")
    print(f"    Symbol: {symbol} | Timeframe: {timeframe}")
    print(f"    Goal: {goal}")

    try:
        agent_response = execute_agent(
            symbol=symbol,
            timeframe=timeframe,
            goal=goal,
        )
    except (ValueError, RuntimeError) as exc:
        print(f"    ERROR: {exc}")
        return {"name": name, "error": str(exc), "passed": False}

    response_text = agent_response.response
    actual_tools = [tc.tool_name for tc in agent_response.tool_calls_made]

    tools_ok, tools_called, tools_missing = _check_expected_tools(actual_tools, expected_tools)
    count_ok, count_detail = _check_tool_count(len(actual_tools), min_calls, max_calls)
    numbers_ok, number_count = _check_has_numbers(response_text)
    markdown_ok, markdown_detail = _check_markdown(response_text)

    checks = {
        "expected_tools_called": tools_ok,
        "tool_count_in_range": count_ok,
        "has_numbers": numbers_ok,
        "is_markdown": markdown_ok,
    }
    passed = all(checks.values())

    response_path = output_dir / f"{name}_response.md"
    response_path.write_text(response_text, encoding="utf-8")

    result: dict[str, object] = {
        "name": name,
        "symbol": symbol,
        "timeframe": timeframe,
        "goal": goal,
        "passed": passed,
        "checks": checks,
        "details": {
            "tools_called": actual_tools,
            "expected_tools": expected_tools,
            "tools_missing": tools_missing,
            "tool_count": count_detail,
            "number_count": number_count,
            "markdown": markdown_detail,
            "iterations": agent_response.iterations,
            "model": agent_response.model,
            "response_word_count": len(response_text.split()),
        },
    }

    status = "PASS" if passed else "FAIL"
    print(f"    Result: {status}")
    print(f"    Tools called:  {actual_tools}")
    print(f"    Tool count:    {count_detail} {'OK' if count_ok else 'FAIL'}")
    print(f"    Numbers found: {number_count} {'OK' if numbers_ok else 'FAIL'}")
    print(f"    Markdown:      {markdown_detail} {'OK' if markdown_ok else 'FAIL'}")

    return result


def run_evaluation(scenario_names: list[str] | None, output_dir: Path) -> None:
    """Run all (or selected) scenarios and produce a summary report."""
    api_key = os.environ.get("OPENAI_API_KEY")
    polygon_key = os.environ.get("POLYGON_API_KEY")
    if not api_key:
        print("ERROR: OPENAI_API_KEY is required.")
        sys.exit(1)
    if not polygon_key:
        print("WARNING: POLYGON_API_KEY not set. Tool calls that fetch data may fail.")

    output_dir.mkdir(parents=True, exist_ok=True)

    scenarios = SCENARIOS
    if scenario_names:
        scenarios = [s for s in SCENARIOS if s["name"] in scenario_names]
        if not scenarios:
            print(f"ERROR: No matching scenarios for: {scenario_names}")
            sys.exit(1)

    print(f"Running {len(scenarios)} scenario(s)...")

    results: list[dict[str, object]] = []
    for scenario in scenarios:
        result = evaluate_scenario(scenario, output_dir)
        results.append(result)

    passed = sum(1 for r in results if r.get("passed"))
    total = len(results)

    report = {
        "timestamp": datetime.now(datetime.UTC).isoformat(),
        "total": total,
        "passed": passed,
        "failed": total - passed,
        "pass_rate": round(passed / total, 3) if total else 0,
        "scenarios": results,
    }

    report_path = output_dir / "report.json"
    report_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    print(f"\n{'='*60}")
    print(f"AGENT EVALUATION SUMMARY: {passed}/{total} passed ({report['pass_rate']*100:.0f}%)")
    print(f"{'='*60}")
    for r in results:
        status = "PASS" if r.get("passed") else "FAIL"
        print(f"  [{status}] {r['name']}")
    print(f"\nReport saved to {report_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate AI agent on golden-path scenarios")
    parser.add_argument(
        "--output-dir",
        default="eval_results/agent/",
        help="Directory for output files (default: eval_results/agent/)",
    )
    parser.add_argument(
        "--scenarios",
        default="",
        help="Comma-separated scenario names to run (default: all)",
    )
    args = parser.parse_args()

    scenario_names = (
        [s.strip() for s in args.scenarios.split(",") if s.strip()]
        if args.scenarios
        else None
    )

    run_evaluation(scenario_names, Path(args.output_dir))


if __name__ == "__main__":
    main()
