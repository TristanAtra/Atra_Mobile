"""
Tests for the AI analyst module: context_builder, llm_client, and analyst.
Uses deterministic fixtures from conftest.py. Never calls real LLM APIs.
"""

from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

from src.core.ai.context_builder import prepare_market_context
from src.core.ai.llm_client import LLMClient, OpenAIClient

# ───────────────────── context_builder ─────────────────────


class TestPrepareMarketContextSections:
    """Verify output contains all expected section headers."""

    def test_contains_all_sections(self, ohlcv_df):
        result = prepare_market_context(ohlcv_df, "AAPL", "1d")

        assert "MARKET CONTEXT: AAPL (1d)" in result
        assert "RECENT PRICE ACTION" in result
        assert "TREND INDICATORS" in result
        assert "MOMENTUM" in result
        assert "VOLATILITY" in result
        assert "KEY PRICE LEVELS" in result
        assert "PRICE STRUCTURE" in result


class TestPrepareMarketContextIndicators:
    """Verify computed indicator values appear in the output."""

    def test_contains_indicator_values(self, ohlcv_df):
        result = prepare_market_context(ohlcv_df, "AAPL", "1d")

        assert "SMA(20)" in result
        assert "EMA(21)" in result
        assert "RSI(14)" in result
        assert "MACD(12,26,9)" in result
        assert "Bollinger(20,2)" in result
        assert "ATR(14)" in result

    def test_contains_price_levels(self, ohlcv_df):
        result = prepare_market_context(ohlcv_df, "AAPL", "1d")

        assert "20-bar High" in result
        assert "20-bar Low" in result
        assert "50-bar High" in result
        assert "50-bar Low" in result


class TestPrepareMarketContextEdgeCases:
    """Edge cases: short DataFrames, flat markets, empty DataFrames."""

    def test_short_dataframe(self):
        n = 5
        df = pd.DataFrame(
            {
                "open": np.arange(100, 100 + n, dtype=float),
                "high": np.arange(101, 101 + n, dtype=float),
                "low": np.arange(99, 99 + n, dtype=float),
                "close": np.arange(100, 100 + n, dtype=float),
                "volume": [1000.0] * n,
            },
            index=pd.date_range("2024-01-01", periods=n, freq="D"),
        )

        result = prepare_market_context(df, "TEST", "1h")

        assert "MARKET CONTEXT: TEST (1h)" in result
        assert "last 5 bars" in result
        assert "SMA(50): insufficient data" in result

    def test_flat_market_no_errors(self, flat_ohlcv_df):
        result = prepare_market_context(flat_ohlcv_df, "FLAT", "1d")

        assert "MARKET CONTEXT: FLAT (1d)" in result
        assert "SMA(20)" in result
        assert "ATR(14)" in result

    def test_empty_dataframe(self):
        df = pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
        result = prepare_market_context(df, "EMPTY", "1d")

        assert "No data available" in result


# ───────────────────── llm_client ─────────────────────


class TestOpenAIClient:
    """Mock the OpenAI SDK to test OpenAIClient without real API calls."""

    def test_chat_returns_content(self):
        mock_openai = MagicMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "## Trend\nBullish."
        mock_openai.chat.completions.create.return_value = mock_response

        with patch("src.core.ai.llm_client.openai.OpenAI", return_value=mock_openai):
            client = OpenAIClient(api_key="test-key", model="gpt-4o-mini")

        result = client.chat("system prompt", "user prompt")

        assert result == "## Trend\nBullish."
        mock_openai.chat.completions.create.assert_called_once()
        call_kwargs = mock_openai.chat.completions.create.call_args[1]
        assert call_kwargs["model"] == "gpt-4o-mini"
        assert call_kwargs["temperature"] == 0.3

    def test_handles_api_error(self):
        import openai as openai_sdk

        mock_openai = MagicMock()
        mock_openai.chat.completions.create.side_effect = openai_sdk.APIConnectionError(request=MagicMock())

        with patch("src.core.ai.llm_client.openai.OpenAI", return_value=mock_openai):
            client = OpenAIClient(api_key="test-key", model="gpt-4o-mini")

        with pytest.raises(openai_sdk.APIConnectionError):
            client.chat("system prompt", "user prompt")


# ───────────────────── analyst ─────────────────────


class TestAnalyzeChart:
    """Mock DataProvider and LLMClient to test the orchestrator."""

    def test_calls_llm_with_context(self, ohlcv_df):
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.return_value = "## Analysis\nTest result."

        with patch("src.core.ai.analyst.shared_data_provider") as mock_provider:
            mock_provider.get_data_stale_first.return_value = ohlcv_df

            from src.core.ai.analyst import analyze_chart

            result = analyze_chart("AAPL", "1d", mock_llm)

        assert result == "## Analysis\nTest result."
        mock_provider.get_data_stale_first.assert_called_once_with("AAPL", "1d")
        mock_llm.chat.assert_called_once()

        system_prompt, user_prompt = mock_llm.chat.call_args[0]
        assert "technical analyst" in system_prompt
        assert "MARKET CONTEXT: AAPL" in user_prompt

    def test_empty_data_raises(self):
        mock_llm = MagicMock(spec=LLMClient)

        with patch("src.core.ai.analyst.shared_data_provider") as mock_provider:
            mock_provider.get_data_stale_first.return_value = pd.DataFrame()

            from src.core.ai.analyst import analyze_chart

            with pytest.raises(ValueError, match="No market data available"):
                analyze_chart("INVALID", "1d", mock_llm)

        mock_llm.chat.assert_not_called()


# ───────────────────── classify_question ─────────────────────


class TestClassifyQuestion:
    """Test the LLM-based finance/trading relevance classifier."""

    def test_accepts_finance_question(self):
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.return_value = "YES"

        from src.core.ai.analyst import classify_question

        assert classify_question("What does the RSI indicate?", mock_llm) is True
        mock_llm.chat.assert_called_once()

    def test_rejects_non_finance_question(self):
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.return_value = "NO"

        from src.core.ai.analyst import classify_question

        assert classify_question("What is the weather today?", mock_llm) is False
        mock_llm.chat.assert_called_once()


# ───────────────────── ask_chart_question ─────────────────────


class TestAskChartQuestion:
    """Mock DataProvider and LLMClient to test the Q&A orchestrator."""

    def test_returns_answer(self, ohlcv_df):
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.side_effect = ["YES", "RSI is at 55, neutral."]

        with patch("src.core.ai.analyst.shared_data_provider") as mock_provider:
            mock_provider.get_data_stale_first.return_value = ohlcv_df

            from src.core.ai.analyst import ask_chart_question

            result = ask_chart_question("AAPL", "1d", "What is the RSI?", mock_llm)

        assert result == "RSI is at 55, neutral."
        assert mock_llm.chat.call_count == 2
        mock_provider.get_data_stale_first.assert_called_once_with("AAPL", "1d")

        _, answer_call = mock_llm.chat.call_args_list
        system_prompt, user_prompt = answer_call[0]
        assert "technical analyst assistant" in system_prompt
        assert "User Question: What is the RSI?" in user_prompt

    def test_rejects_non_finance_question(self):
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.return_value = "NO"

        from src.core.ai.analyst import QuestionRejectedError, ask_chart_question

        with pytest.raises(QuestionRejectedError, match="financial markets or trading"):
            ask_chart_question("AAPL", "1d", "What is the weather?", mock_llm)

        mock_llm.chat.assert_called_once()
