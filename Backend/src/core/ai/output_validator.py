"""
LLM output validation for analysis and Q&A responses.

Checks structural compliance (expected sections), numeric density,
hallucination detection (numbers not grounded in the context), and
frontend-parser compatibility.
"""

from __future__ import annotations

import logging
import re

from pydantic import BaseModel

logger = logging.getLogger(__name__)

EXPECTED_SECTIONS: list[str] = ["Trend", "Momentum", "Volatility", "Key Levels", "Bias"]

_HEADING_RE = re.compile(r"^##\s+(.+)$", re.MULTILINE)
_NUMBER_RE = re.compile(r"\d+\.?\d*")


class ValidationResult(BaseModel):
    """Result of validating a structured analysis output."""

    has_all_sections: bool
    section_names: list[str]
    missing_sections: list[str]
    extra_sections: list[str]
    number_count: int
    word_count: int
    hallucination_suspects: list[str]
    frontend_parse_ok: bool
    score: float


class QAValidationResult(BaseModel):
    """Result of validating a Q&A response."""

    number_count: int
    word_count: int
    references_data: bool
    hallucination_suspects: list[str]
    score: float


def _extract_headings(text: str) -> list[str]:
    """Return all ``## Heading`` strings found in *text*."""
    return _HEADING_RE.findall(text)


def _extract_numbers(text: str) -> list[str]:
    """Return all decimal-number strings found in *text*."""
    return _NUMBER_RE.findall(text)


def _numbers_match(a: float, b: float, tolerance_pct: float = 0.5) -> bool:
    """True when *a* and *b* are within *tolerance_pct*% of each other."""
    if b == 0:
        return a == 0
    return abs(a - b) / abs(b) <= tolerance_pct / 100.0


def _find_hallucinations(output_numbers: list[str], context_numbers: list[str]) -> list[str]:
    """Return output numbers not grounded in the context (within 0.5% tolerance)."""
    context_floats = []
    for n in context_numbers:
        try:
            context_floats.append(float(n))
        except ValueError:
            continue

    suspects: list[str] = []
    for n_str in output_numbers:
        try:
            n_val = float(n_str)
        except ValueError:
            continue
        if any(_numbers_match(n_val, ctx) for ctx in context_floats):
            continue
        suspects.append(f"{n_str} not found in context")
    return suspects


def _has_preamble(text: str) -> bool:
    """True if there is non-whitespace text before the first ``## `` heading."""
    first_heading = _HEADING_RE.search(text)
    if first_heading is None:
        return True
    preamble = text[: first_heading.start()].strip()
    return len(preamble) > 0


def validate_analysis(output: str, context: str) -> ValidationResult:
    """Validate a structured LLM analysis against its source context.

    Args:
        output: The Markdown analysis produced by the LLM.
        context: The structured market-context string fed to the LLM.

    Returns:
        A :class:`ValidationResult` with quality metrics.
    """
    headings = _extract_headings(output)
    headings_lower = [h.strip().lower() for h in headings]
    expected_lower = [s.lower() for s in EXPECTED_SECTIONS]

    missing = [s for s, sl in zip(EXPECTED_SECTIONS, expected_lower) if sl not in headings_lower]
    extra = [h for h in headings if h.strip().lower() not in expected_lower]
    has_all = len(missing) == 0

    output_numbers = _extract_numbers(output)
    context_numbers = _extract_numbers(context)
    number_count = len(output_numbers)
    word_count = len(output.split())

    hallucinations = _find_hallucinations(output_numbers, context_numbers)

    preamble = _has_preamble(output)
    frontend_ok = has_all and not preamble

    score = 0.0
    if has_all:
        score += 30.0
    if number_count > 10:
        score += 20.0
    if not hallucinations:
        score += 30.0
    if frontend_ok:
        score += 10.0
    if 100 <= word_count <= 500:
        score += 10.0

    return ValidationResult(
        has_all_sections=has_all,
        section_names=headings,
        missing_sections=missing,
        extra_sections=extra,
        number_count=number_count,
        word_count=word_count,
        hallucination_suspects=hallucinations,
        frontend_parse_ok=frontend_ok,
        score=score,
    )


def validate_qa_response(output: str, context: str) -> QAValidationResult:
    """Validate a Q&A response against its source context.

    Args:
        output: The Markdown answer produced by the LLM.
        context: The structured market-context string fed to the LLM.

    Returns:
        A :class:`QAValidationResult` with quality metrics.
    """
    output_numbers = _extract_numbers(output)
    context_numbers = _extract_numbers(context)
    number_count = len(output_numbers)
    word_count = len(output.split())

    references_data = number_count >= 3

    hallucinations = _find_hallucinations(output_numbers, context_numbers)

    score = 0.0
    if references_data:
        score += 40.0
    if not hallucinations:
        score += 40.0
    if 50 <= word_count <= 500:
        score += 20.0

    return QAValidationResult(
        number_count=number_count,
        word_count=word_count,
        references_data=references_data,
        hallucination_suspects=hallucinations,
        score=score,
    )
