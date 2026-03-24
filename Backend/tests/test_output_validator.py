"""
Tests for src/core/ai/output_validator.

Uses deterministic strings (no LLM calls). Covers structural validation,
hallucination detection, score thresholds, and edge cases.
"""

from src.core.ai.output_validator import (
    QAValidationResult,
    ValidationResult,
    validate_analysis,
    validate_qa_response,
)

# ---------------------------------------------------------------------------
# Fixtures: sample outputs and context
# ---------------------------------------------------------------------------

SAMPLE_CONTEXT = (
    "=== MARKET CONTEXT: AAPL (1d) ===\n"
    "Bars: 50 | Latest: 2024-02-19\n"
    "Current Price: 185.40\n\n"
    "--- TREND INDICATORS ---\n"
    "SMA(20): 183.25 | Price 1.17% above | rising\n"
    "SMA(50): 181.58 | Price 2.10% above | rising\n"
    "EMA(21): 183.90 | Price 0.82% above | rising\n\n"
    "--- MOMENTUM ---\n"
    "RSI(14): 62.30 (neutral) | rising\n"
    "MACD(12,26,9): 1.2500 | Signal: 0.9800 | Histogram: 0.2700 (expanding) | above signal (bullish)\n\n"
    "--- VOLATILITY ---\n"
    "Bollinger(20,2): Upper 188.50 | Middle 183.25 | Lower 178.00\n"
    "  Band position: 70.48% (0=lower, 100=upper) | Bands expanding\n"
    "ATR(14): 2.85 (1.54% of price) | decreasing\n\n"
    "--- KEY PRICE LEVELS ---\n"
    "20-bar High: 187.30 (-1.02% away) | 20-bar Low: 179.10 (3.52% away)\n"
    "50-bar High: 189.50 (-2.16% away) | 50-bar Low: 175.20 (5.82% away)\n\n"
    "--- PRICE STRUCTURE ---\n"
    "Bullish structure: higher highs and higher lows\n"
)

PERFECT_OUTPUT = (
    "## Trend\n"
    "The primary trend is **Bullish**. Price at 185.40 is 1.17% above SMA(20) at 183.25 "
    "and 2.10% above SMA(50) at 181.58, both of which are rising. "
    "Price structure shows higher highs and higher lows. Conviction: **High**.\n\n"
    "## Momentum\n"
    "RSI(14) is at 62.30, in neutral territory but rising, suggesting building bullish momentum. "
    "MACD(12,26,9) at 1.2500 is above its signal line at 0.9800 with the histogram at 0.2700 expanding. "
    "No divergences detected between price and momentum. Conviction: **Medium**.\n\n"
    "## Volatility\n"
    "Price sits at 70.48% of the Bollinger Band range (Upper 188.50, Lower 178.00), "
    "indicating it is in the upper half but not overextended. "
    "ATR(14) is 2.85 (1.54% of price) and decreasing, suggesting volatility is contracting. "
    "Contracting ATR with expanding Bollinger Bands may precede a directional move.\n\n"
    "## Key Levels\n"
    "Nearest resistance is the 20-bar high at 187.30, just 1.02% above current price. "
    "Nearest support is the 20-bar low at 179.10, 3.52% below current price.\n\n"
    "## Bias\n"
    "**Bullish** — price is 2.10% above a rising SMA(50) at 181.58 with expanding MACD histogram.\n"
)

MISSING_SECTIONS_OUTPUT = (
    "## Trend\n"
    "The trend is bullish. SMA(20) at 183.25 is below price at 185.40.\n\n"
    "## Momentum\n"
    "RSI at 62.30 is neutral.\n\n"
    "## Bias\n"
    "Bullish.\n"
)

HALLUCINATED_OUTPUT = (
    "## Trend\n"
    "Price at 185.40 is above SMA(20) at 183.25. The 200-day MA is at 195.75.\n\n"
    "## Momentum\n"
    "RSI is at 62.30 which is neutral. The stochastic oscillator reads 78.50.\n\n"
    "## Volatility\n"
    "ATR is 2.85. Bollinger upper at 188.50 and lower at 178.00.\n\n"
    "## Key Levels\n"
    "Support at 179.10 and resistance at 187.30.\n\n"
    "## Bias\n"
    "Bullish based on the 195.75 MA support.\n"
)

PREAMBLE_OUTPUT = (
    "Here is my analysis of AAPL:\n\n"
    "## Trend\n"
    "Bullish. SMA(20) at 183.25.\n\n"
    "## Momentum\n"
    "RSI(14) at 62.30.\n\n"
    "## Volatility\n"
    "ATR(14) at 2.85.\n\n"
    "## Key Levels\n"
    "Resistance at 187.30.\n\n"
    "## Bias\n"
    "Bullish.\n"
)


# ---------------------------------------------------------------------------
# Tests: validate_analysis
# ---------------------------------------------------------------------------


class TestValidateAnalysisPerfect:
    """Perfect output should score above 80."""

    def test_perfect_score_above_80(self) -> None:
        result = validate_analysis(PERFECT_OUTPUT, SAMPLE_CONTEXT)
        assert isinstance(result, ValidationResult)
        assert result.score > 80

    def test_perfect_has_all_sections(self) -> None:
        result = validate_analysis(PERFECT_OUTPUT, SAMPLE_CONTEXT)
        assert result.has_all_sections is True
        assert result.missing_sections == []

    def test_perfect_no_hallucinations(self) -> None:
        result = validate_analysis(PERFECT_OUTPUT, SAMPLE_CONTEXT)
        assert result.hallucination_suspects == []

    def test_perfect_frontend_ok(self) -> None:
        result = validate_analysis(PERFECT_OUTPUT, SAMPLE_CONTEXT)
        assert result.frontend_parse_ok is True

    def test_perfect_has_numbers(self) -> None:
        result = validate_analysis(PERFECT_OUTPUT, SAMPLE_CONTEXT)
        assert result.number_count > 10


class TestValidateAnalysisMissingSections:
    """Missing sections should lower score and flag them."""

    def test_missing_sections_detected(self) -> None:
        result = validate_analysis(MISSING_SECTIONS_OUTPUT, SAMPLE_CONTEXT)
        assert result.has_all_sections is False
        assert "Volatility" in result.missing_sections
        assert "Key Levels" in result.missing_sections

    def test_missing_sections_score_below_60(self) -> None:
        result = validate_analysis(MISSING_SECTIONS_OUTPUT, SAMPLE_CONTEXT)
        assert result.score < 60


class TestValidateAnalysisHallucinations:
    """Outputs with fabricated numbers should flag hallucinations."""

    def test_hallucination_detected(self) -> None:
        result = validate_analysis(HALLUCINATED_OUTPUT, SAMPLE_CONTEXT)
        assert len(result.hallucination_suspects) > 0

    def test_hallucination_contains_suspect_value(self) -> None:
        result = validate_analysis(HALLUCINATED_OUTPUT, SAMPLE_CONTEXT)
        suspect_numbers = [s.split(" ")[0] for s in result.hallucination_suspects]
        assert "195.75" in suspect_numbers or "78.50" in suspect_numbers


class TestValidateAnalysisPreamble:
    """Preamble text before the first heading should fail frontend_parse_ok."""

    def test_preamble_fails_frontend(self) -> None:
        result = validate_analysis(PREAMBLE_OUTPUT, SAMPLE_CONTEXT)
        assert result.frontend_parse_ok is False

    def test_preamble_still_has_sections(self) -> None:
        result = validate_analysis(PREAMBLE_OUTPUT, SAMPLE_CONTEXT)
        assert result.has_all_sections is True


class TestValidateAnalysisEdgeCases:
    """Edge cases: empty output, no numbers."""

    def test_empty_output(self) -> None:
        result = validate_analysis("", SAMPLE_CONTEXT)
        assert result.has_all_sections is False
        assert result.number_count == 0
        assert result.word_count == 0
        assert result.frontend_parse_ok is False
        assert result.score < 50

    def test_no_numbers(self) -> None:
        output = (
            "## Trend\nBullish.\n\n"
            "## Momentum\nStrong.\n\n"
            "## Volatility\nLow.\n\n"
            "## Key Levels\nNearby.\n\n"
            "## Bias\nBullish.\n"
        )
        result = validate_analysis(output, SAMPLE_CONTEXT)
        assert result.number_count == 0
        assert result.has_all_sections is True

    def test_extra_sections_detected(self) -> None:
        output = (
            "## Trend\nBullish. Price at 185.40.\n\n"
            "## Momentum\nRSI at 62.30.\n\n"
            "## Volatility\nATR at 2.85.\n\n"
            "## Key Levels\nResistance at 187.30.\n\n"
            "## Bias\nBullish.\n\n"
            "## Disclaimer\nNot financial advice.\n"
        )
        result = validate_analysis(output, SAMPLE_CONTEXT)
        assert "Disclaimer" in result.extra_sections


# ---------------------------------------------------------------------------
# Tests: validate_qa_response
# ---------------------------------------------------------------------------


class TestValidateQAResponse:
    """Basic Q&A validation checks."""

    def test_good_qa_response(self) -> None:
        qa_output = (
            "RSI(14) is currently at 62.30, which is in the neutral zone. "
            "The MACD at 1.2500 is above its signal line at 0.9800. "
            "This suggests moderate bullish momentum with price at 185.40."
        )
        result = validate_qa_response(qa_output, SAMPLE_CONTEXT)
        assert isinstance(result, QAValidationResult)
        assert result.references_data is True
        assert result.number_count >= 3

    def test_qa_no_numbers(self) -> None:
        qa_output = "The market looks strong with bullish momentum."
        result = validate_qa_response(qa_output, SAMPLE_CONTEXT)
        assert result.references_data is False
        assert result.number_count < 3

    def test_qa_empty_output(self) -> None:
        result = validate_qa_response("", SAMPLE_CONTEXT)
        assert result.number_count == 0
        assert result.word_count == 0
        assert result.references_data is False
        assert result.score < 50

    def test_qa_hallucination_detected(self) -> None:
        qa_output = (
            "The price is at 185.40 and the RSI at 62.30, but the "
            "Williams %R is showing 95.50 which confirms overbought."
        )
        result = validate_qa_response(qa_output, SAMPLE_CONTEXT)
        suspect_numbers = [s.split(" ")[0] for s in result.hallucination_suspects]
        assert "95.50" in suspect_numbers
