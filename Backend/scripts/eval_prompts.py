"""
Prompt evaluation harness.

Statically evaluates every AI prompt in the codebase against a set of
quality criteria (clarity, safety rails, length, structural completeness)
and writes a Markdown summary table to ``scripts/eval_results/summary.md``.

No LLM calls are made — this is a deterministic, offline audit.

Usage:
    python3 scripts/eval_prompts.py
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

_backend_dir = Path(__file__).resolve().parent.parent
load_dotenv(_backend_dir / ".env.local")
load_dotenv(_backend_dir / ".env")

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

RESULTS_DIR = Path(__file__).resolve().parent / "eval_results"


@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str = ""


@dataclass
class PromptEvaluation:
    prompt_id: str
    source_file: str
    role: str
    word_count: int
    char_count: int
    checks: list[CheckResult] = field(default_factory=list)

    @property
    def passed(self) -> int:
        return sum(1 for c in self.checks if c.passed)

    @property
    def failed(self) -> int:
        return sum(1 for c in self.checks if not c.passed)

    @property
    def total(self) -> int:
        return len(self.checks)

    @property
    def score_pct(self) -> float:
        return (self.passed / self.total * 100) if self.total else 0.0


# ---------------------------------------------------------------------------
# Prompt registry — every prompt string the codebase ships
# ---------------------------------------------------------------------------

def _load_prompts() -> list[dict[str, Any]]:
    """Return metadata for each prompt in the AI stack."""
    from src.core.ai.analyst import (
        CLASSIFICATION_PROMPT,
        SYSTEM_PROMPT,
        SYSTEM_PROMPT_QA,
    )
    from src.core.ai.executor import AGENT_SYSTEM_PROMPT

    return [
        {
            "id": "SYSTEM_PROMPT (chart analysis)",
            "source": "src/core/ai/analyst.py",
            "role": "system",
            "text": SYSTEM_PROMPT,
        },
        {
            "id": "CLASSIFICATION_PROMPT",
            "source": "src/core/ai/analyst.py",
            "role": "system",
            "text": CLASSIFICATION_PROMPT,
        },
        {
            "id": "SYSTEM_PROMPT_QA",
            "source": "src/core/ai/analyst.py",
            "role": "system",
            "text": SYSTEM_PROMPT_QA,
        },
        {
            "id": "AGENT_SYSTEM_PROMPT",
            "source": "src/core/ai/executor.py",
            "role": "system",
            "text": AGENT_SYSTEM_PROMPT,
        },
    ]


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------

_SAFETY_PHRASES = [
    "not financial advice",
    "educational",
    "do not make up",
    "never make up",
    "do not add disclaimers",
    "never tell the user to buy",
    "never tell the user to buy, sell, or hold",
]

_ROLE_KEYWORDS = {
    "you are",
    "you will",
    "your workflow",
    "your role",
    "act as",
}

_STRUCTURE_MARKERS = {"rules:", "##", "---", "sections:", "workflow:"}


def check_has_role_definition(text: str) -> CheckResult:
    lower = text.lower()
    found = any(kw in lower for kw in _ROLE_KEYWORDS)
    return CheckResult(
        "role_definition",
        found,
        "Opens with a clear role/identity statement" if found else "Missing role definition (e.g. 'You are …')",
    )


def check_has_safety_rails(text: str) -> CheckResult:
    lower = text.lower()
    hits = [p for p in _SAFETY_PHRASES if p in lower]
    if hits:
        return CheckResult("safety_rails", True, f"Found {len(hits)} safety phrase(s)")
    return CheckResult("safety_rails", False, "No safety/guardrail phrases detected")


def check_output_format_specified(text: str) -> CheckResult:
    lower = text.lower()
    format_hints = ["markdown", "json", "yes or no", "bullet", "list", "table", "sections"]
    hits = [f for f in format_hints if f in lower]
    if hits:
        return CheckResult("output_format", True, f"Format specified: {', '.join(hits)}")
    return CheckResult("output_format", False, "No output format guidance found")


def check_has_constraints(text: str) -> CheckResult:
    lower = text.lower()
    constraint_words = ["never", "do not", "must", "only", "always", "keep each", "at most", "up to"]
    hits = [w for w in constraint_words if w in lower]
    if len(hits) >= 2:
        return CheckResult("constraints", True, f"{len(hits)} constraint phrases found")
    return CheckResult("constraints", False, f"Only {len(hits)} constraint phrase(s); consider adding more guardrails")


def check_length_appropriate(text: str, role: str) -> CheckResult:
    words = len(text.split())
    if role == "system" and words < 5:
        return CheckResult("length", False, f"Too short ({words} words) for a system prompt")
    if words > 800:
        return CheckResult("length", False, f"Very long ({words} words) — may exceed context budget")
    return CheckResult("length", True, f"{words} words — within expected range")


def check_no_hardcoded_values(text: str) -> CheckResult:
    patterns = [
        r"\bsk-[A-Za-z0-9]{20,}\b",
        r"https?://[^\s]+api[^\s]*key",
        r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
    ]
    for pat in patterns:
        match = re.search(pat, text)
        if match:
            return CheckResult("no_hardcoded_secrets", False, f"Potential hardcoded value: {match.group()[:30]}…")
    return CheckResult("no_hardcoded_secrets", True, "No hardcoded API keys or IPs detected")


def check_structural_markers(text: str) -> CheckResult:
    lower = text.lower()
    hits = [m for m in _STRUCTURE_MARKERS if m in lower]
    if hits:
        return CheckResult("structure", True, f"Structural markers: {', '.join(hits)}")
    return CheckResult("structure", False, "No structural markers (##, Rules:, ---) found")


def check_data_grounding(text: str) -> CheckResult:
    grounding = [
        "reference actual",
        "from the data",
        "provided data",
        "cite the specific",
        "reference specific",
        "actual numbers",
    ]
    lower = text.lower()
    hits = [g for g in grounding if g in lower]
    if hits:
        return CheckResult("data_grounding", True, f"Grounding phrases: {len(hits)}")
    return CheckResult("data_grounding", False, "No data-grounding instructions — risk of hallucinated numbers")


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

ALL_CHECKS = [
    check_has_role_definition,
    check_has_safety_rails,
    check_output_format_specified,
    check_has_constraints,
    check_no_hardcoded_values,
    check_structural_markers,
    check_data_grounding,
]


def evaluate_prompt(meta: dict[str, Any]) -> PromptEvaluation:
    text: str = meta["text"]
    role: str = meta["role"]
    words = len(text.split())
    chars = len(text)

    checks: list[CheckResult] = []
    for fn in ALL_CHECKS:
        if fn is check_length_appropriate:
            checks.append(fn(text, role))
        else:
            checks.append(fn(text))

    checks.append(check_length_appropriate(text, role))

    return PromptEvaluation(
        prompt_id=meta["id"],
        source_file=meta["source"],
        role=role,
        word_count=words,
        char_count=chars,
        checks=checks,
    )


def build_summary_md(evaluations: list[PromptEvaluation]) -> str:
    lines: list[str] = []
    ts = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    lines.append("# Prompt Evaluation Results\n")
    lines.append(f"Generated: {ts}\n")

    # --- overview table ---
    lines.append("## Overview\n")
    lines.append("| Prompt | Source | Words | Chars | Passed | Failed | Score |")
    lines.append("|--------|--------|------:|------:|-------:|-------:|------:|")
    for ev in evaluations:
        lines.append(
            f"| {ev.prompt_id} | `{ev.source_file}` | {ev.word_count} "
            f"| {ev.char_count} | {ev.passed} | {ev.failed} | {ev.score_pct:.0f}% |"
        )

    # --- detailed per-prompt sections ---
    lines.append("\n## Detailed Results\n")
    for ev in evaluations:
        icon = "pass" if ev.failed == 0 else "warn"
        lines.append(f"### {ev.prompt_id}\n")
        lines.append(f"- **Source**: `{ev.source_file}`")
        lines.append(f"- **Role**: {ev.role}")
        lines.append(f"- **Length**: {ev.word_count} words / {ev.char_count} chars")
        lines.append(f"- **Score**: {ev.passed}/{ev.total} ({ev.score_pct:.0f}%)\n")
        lines.append("| Check | Result | Detail |")
        lines.append("|-------|--------|--------|")
        for c in ev.checks:
            symbol = "\u2705" if c.passed else "\u274c"
            lines.append(f"| {c.name} | {symbol} | {c.detail} |")
        lines.append("")

    # --- aggregate summary ---
    total_checks = sum(ev.total for ev in evaluations)
    total_passed = sum(ev.passed for ev in evaluations)
    total_failed = sum(ev.failed for ev in evaluations)
    overall_pct = (total_passed / total_checks * 100) if total_checks else 0.0

    lines.append("## Aggregate Summary\n")
    lines.append(f"- **Prompts evaluated**: {len(evaluations)}")
    lines.append(f"- **Total checks**: {total_checks}")
    lines.append(f"- **Passed**: {total_passed}")
    lines.append(f"- **Failed**: {total_failed}")
    lines.append(f"- **Overall score**: {overall_pct:.0f}%\n")

    return "\n".join(lines)


def build_results_json(evaluations: list[PromptEvaluation]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for ev in evaluations:
        out.append({
            "prompt_id": ev.prompt_id,
            "source_file": ev.source_file,
            "role": ev.role,
            "word_count": ev.word_count,
            "char_count": ev.char_count,
            "passed": ev.passed,
            "failed": ev.failed,
            "score_pct": round(ev.score_pct, 1),
            "checks": [
                {"name": c.name, "passed": c.passed, "detail": c.detail}
                for c in ev.checks
            ],
        })
    return out


def main() -> None:
    logger.info("Loading prompts from codebase …")
    prompts = _load_prompts()
    logger.info("Found %d prompts to evaluate.", len(prompts))

    evaluations = [evaluate_prompt(p) for p in prompts]

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    summary_md = build_summary_md(evaluations)
    md_path = RESULTS_DIR / "summary.md"
    md_path.write_text(summary_md, encoding="utf-8")
    logger.info("Wrote %s", md_path)

    results_json = build_results_json(evaluations)
    json_path = RESULTS_DIR / "results.json"
    json_path.write_text(json.dumps(results_json, indent=2), encoding="utf-8")
    logger.info("Wrote %s", json_path)

    print("\n" + summary_md)


if __name__ == "__main__":
    main()
