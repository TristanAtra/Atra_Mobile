"""
Tests for the AI analyst module: context_builder, llm_client, and analyst.
Uses deterministic fixtures from conftest.py. Never calls real LLM APIs.
"""

from datetime import UTC
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

from src.core.ai.context_builder import _time_ago, prepare_market_context
from src.core.ai.llm_client import LLMClient, OpenAIClient
from src.models.news_schemas import NewsArticle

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

    def test_with_history_accepts_followup(self):
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.return_value = "YES"

        from src.core.ai.analyst import classify_question
        from src.core.ai.prompts import CLASSIFICATION_PROMPT_WITH_HISTORY

        history = [
            {"role": "user", "content": "Analyze AAPL stock"},
            {"role": "assistant", "content": "AAPL looks bullish. Shall I run a backtest?"},
        ]
        assert classify_question("yes", mock_llm, history=history) is True
        # Should use the history-aware prompt, not the default
        call_args = mock_llm.chat.call_args
        assert call_args[0][0] == CLASSIFICATION_PROMPT_WITH_HISTORY
        assert "Conversation so far:" in call_args[0][1]
        assert "Latest message: yes" in call_args[0][1]

    def test_without_history_uses_default_prompt(self):
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.return_value = "NO"

        from src.core.ai.analyst import classify_question
        from src.core.ai.prompts import CLASSIFICATION_PROMPT

        assert classify_question("yes", mock_llm) is False
        call_args = mock_llm.chat.call_args
        assert call_args[0][0] == CLASSIFICATION_PROMPT

    def test_with_history_limits_to_last_3_turns(self):
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.return_value = "YES"

        from src.core.ai.analyst import classify_question

        history = [{"role": "user", "content": f"message {i}"} for i in range(6)]
        classify_question("go ahead", mock_llm, history=history)
        user_prompt = mock_llm.chat.call_args[0][1]
        # Only last 3 turns should be included
        assert "message 3" in user_prompt
        assert "message 4" in user_prompt
        assert "message 5" in user_prompt
        assert "message 0" not in user_prompt


class TestIsFinanceRelatedQuestion:
    def test_keyword_short_circuit(self):
        mock_llm = MagicMock(spec=LLMClient)

        from src.core.ai.analyst import is_finance_related_question

        assert is_finance_related_question("Analyze RSI for AAPL", mock_llm) is True
        mock_llm.chat.assert_not_called()

    def test_llm_fallback_for_ambiguous_question(self):
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.return_value = "YES"

        from src.core.ai.analyst import is_finance_related_question

        assert is_finance_related_question("How should I interpret this setup?", mock_llm) is True
        mock_llm.chat.assert_called_once()

    def test_passes_history_to_classifier(self):
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.return_value = "YES"

        from src.core.ai.analyst import is_finance_related_question
        from src.core.ai.prompts import CLASSIFICATION_PROMPT_WITH_HISTORY

        history = [
            {"role": "user", "content": "Analyze AAPL"},
            {"role": "assistant", "content": "AAPL is bullish. Want a backtest?"},
        ]
        # "yes" has no finance keyword — should fall through to LLM with history
        assert is_finance_related_question("yes", mock_llm, history=history) is True
        call_args = mock_llm.chat.call_args
        assert call_args[0][0] == CLASSIFICATION_PROMPT_WITH_HISTORY


class TestFinanceScopeHelpers:
    """Tests for shared finance-domain scope helpers."""

    def test_keyword_gate_accepts_finance_without_llm(self):
        from src.core.ai.analyst import is_finance_related_question

        assert is_finance_related_question("Run a backtest for AAPL RSI strategy", None) is True

    def test_keyword_gate_rejects_non_finance_without_llm(self):
        from src.core.ai.analyst import is_finance_related_question

        assert is_finance_related_question("Tell me a joke", None) is False

    def test_ambiguous_uses_llm_fallback(self):
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.return_value = "YES"

        from src.core.ai.analyst import is_finance_related_question

        assert is_finance_related_question("which ai are you", mock_llm) is True
        mock_llm.chat.assert_called_once()


# ───────────────────── ask_chart_question ─────────────────────


class TestAskChartQuestion:
    """Mock DataProvider and LLMClient to test the Q&A orchestrator."""

    def test_returns_answer(self, ohlcv_df):
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.return_value = "RSI is at 55, neutral."

        with patch("src.core.ai.analyst.shared_data_provider") as mock_provider:
            mock_provider.get_data_stale_first.return_value = ohlcv_df

            from src.core.ai.analyst import ask_chart_question

            result = ask_chart_question("AAPL", "1d", "What is the RSI?", mock_llm)

        assert result == "RSI is at 55, neutral."
        assert mock_llm.chat.call_count == 1
        mock_provider.get_data_stale_first.assert_called_once_with("AAPL", "1d")

        answer_call = mock_llm.chat.call_args_list[0]
        system_prompt, user_prompt = answer_call[0]
        assert "technical analyst assistant" in system_prompt
        assert "User Question: What is the RSI?" in user_prompt

    def test_rejects_non_finance_question(self):
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.return_value = "NO"

        from src.core.ai.analyst import QuestionRejectedError, ask_chart_question

        with pytest.raises(QuestionRejectedError, match="I can only help with financial markets and trading topics"):
            ask_chart_question("AAPL", "1d", "What is the weather?", mock_llm)

        mock_llm.chat.assert_called_once()


# ───────────────────── context_builder: news section ─────────────────────


_SAMPLE_ARTICLES = [
    NewsArticle(
        title="Apple Beats Q3 Earnings",
        description="Strong revenue growth.",
        published_utc="2026-03-24T10:00:00Z",
        source="Benzinga",
        url="https://example.com/1",
        sentiment="positive",
        sentiment_reasoning="Strong revenue growth and services expansion.",
    ),
    NewsArticle(
        title="Fed Holds Rates Steady",
        description="Central bank maintains rates.",
        published_utc="2026-03-23T14:00:00Z",
        source="Reuters",
        url="https://example.com/2",
        sentiment="neutral",
        sentiment_reasoning="Broad macro topic.",
    ),
]


class TestContextBuilderNewsSection:
    """Verify prepare_market_context handles news_articles correctly."""

    def test_no_news_no_section(self, ohlcv_df):
        result = prepare_market_context(ohlcv_df, "AAPL", "1d")
        assert "RECENT NEWS" not in result

    def test_empty_list_no_section(self, ohlcv_df):
        result = prepare_market_context(ohlcv_df, "AAPL", "1d", news_articles=[])
        assert "RECENT NEWS" not in result

    def test_news_section_present(self, ohlcv_df):
        result = prepare_market_context(ohlcv_df, "AAPL", "1d", news_articles=_SAMPLE_ARTICLES)

        assert "RECENT NEWS & SENTIMENT" in result
        assert "Apple Beats Q3 Earnings" in result
        assert "Fed Holds Rates Steady" in result
        assert "Benzinga" in result
        assert "URL: https://example.com/1" in result
        assert "positive" in result
        assert "neutral" in result

    def test_news_summary_line(self, ohlcv_df):
        result = prepare_market_context(ohlcv_df, "AAPL", "1d", news_articles=_SAMPLE_ARTICLES)
        assert "News summary:" in result
        assert "1 positive" in result
        assert "1 neutral" in result

    def test_all_existing_sections_still_present(self, ohlcv_df):
        result = prepare_market_context(ohlcv_df, "AAPL", "1d", news_articles=_SAMPLE_ARTICLES)

        assert "MARKET CONTEXT: AAPL (1d)" in result
        assert "RECENT PRICE ACTION" in result
        assert "TREND INDICATORS" in result
        assert "MOMENTUM" in result
        assert "VOLATILITY" in result
        assert "KEY PRICE LEVELS" in result
        assert "PRICE STRUCTURE" in result
        assert "RECENT NEWS & SENTIMENT" in result

    def test_article_without_sentiment(self, ohlcv_df):
        article = NewsArticle(
            title="No Sentiment Article",
            description="Desc.",
            published_utc="2026-03-24T10:00:00Z",
            source="Source",
            url="https://example.com/3",
        )
        result = prepare_market_context(ohlcv_df, "AAPL", "1d", news_articles=[article])
        assert "No Sentiment Article" in result
        assert "Sentiment:" not in result


class TestTimeAgo:
    """Verify _time_ago helper."""

    def test_minutes_ago(self):
        from datetime import datetime

        now = datetime(2026, 3, 24, 12, 0, 0, tzinfo=UTC)
        assert _time_ago("2026-03-24T11:30:00Z", now) == "30m ago"

    def test_hours_ago(self):
        from datetime import datetime

        now = datetime(2026, 3, 24, 18, 0, 0, tzinfo=UTC)
        assert _time_ago("2026-03-24T10:00:00Z", now) == "8h ago"

    def test_days_ago(self):
        from datetime import datetime

        now = datetime(2026, 3, 24, 12, 0, 0, tzinfo=UTC)
        assert _time_ago("2026-03-22T12:00:00Z", now) == "2d ago"

    def test_empty_string(self):
        from datetime import datetime

        now = datetime(2026, 3, 24, 12, 0, 0, tzinfo=UTC)
        assert _time_ago("", now) == ""

    def test_invalid_date(self):
        from datetime import datetime

        now = datetime(2026, 3, 24, 12, 0, 0, tzinfo=UTC)
        assert _time_ago("not-a-date", now) == ""


# ───────────────────── analyst: news integration ─────────────────────


class TestAnalyzeChartWithNews:
    """Verify analyze_chart fetches news and passes them to context."""

    def test_calls_news_provider(self, ohlcv_df):
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.return_value = "## Analysis with news."

        with (
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_dp.get_data_stale_first.return_value = ohlcv_df
            mock_np.fetch_news.return_value = _SAMPLE_ARTICLES

            from src.core.ai.analyst import analyze_chart

            result = analyze_chart("AAPL", "1d", mock_llm)

        mock_np.fetch_news.assert_called_once_with("AAPL")
        mock_llm.chat.assert_called_once()
        _, context = mock_llm.chat.call_args[0]
        assert "RECENT NEWS & SENTIMENT" in context
        assert result == "## Analysis with news."

    def test_works_without_news(self, ohlcv_df):
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.return_value = "## Analysis no news."

        with (
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_dp.get_data_stale_first.return_value = ohlcv_df
            mock_np.fetch_news.return_value = []

            from src.core.ai.analyst import analyze_chart

            result = analyze_chart("AAPL", "1d", mock_llm)

        _, context = mock_llm.chat.call_args[0]
        assert "RECENT NEWS" not in context
        assert result == "## Analysis no news."


class TestAskChartQuestionWithNews:
    """Verify ask_chart_question includes news in context."""

    def test_news_in_qa_context(self, ohlcv_df):
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.side_effect = ["YES", "RSI is neutral, news is positive."]

        with (
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_dp.get_data_stale_first.return_value = ohlcv_df
            mock_np.fetch_news.return_value = _SAMPLE_ARTICLES

            from src.core.ai.analyst import ask_chart_question

            result = ask_chart_question("AAPL", "1d", "What is the outlook?", mock_llm)

        mock_np.fetch_news.assert_called_once_with("AAPL")
        _, answer_call = mock_llm.chat.call_args_list
        _, user_prompt = answer_call[0]
        assert "RECENT NEWS & SENTIMENT" in user_prompt
        assert result == "RSI is neutral, news is positive."
