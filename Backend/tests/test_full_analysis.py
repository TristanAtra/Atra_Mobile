"""
Tests for the /ai/full-analysis endpoint and generate_full_analysis orchestrator.
Follows patterns from test_ai_analyst.py. Never calls real LLM APIs.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.core.ai.llm_client import LLMClient
from src.routers.ai import router


def _make_test_client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


# ──────────────────────────────────────────────────────────────────────
# generate_full_analysis orchestrator
# ──────────────────────────────────────────────────────────────────────


class TestGenerateFullAnalysis:
    """Mock DataProvider and LLMClient to test the full analysis orchestrator."""

    def test_calls_llm_with_correct_prompt(self, ohlcv_df: pd.DataFrame) -> None:
        mock_llm = MagicMock(spec=LLMClient)
        expected = "## Trend Analysis\nBullish."
        mock_llm.chat.return_value = expected

        with (
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_dp.get_data_stale_first.return_value = ohlcv_df
            mock_np.fetch_news.return_value = []

            from src.core.ai.analyst import generate_full_analysis

            result = generate_full_analysis("AAPL", "1d", mock_llm)

        assert result == expected
        mock_dp.get_data_stale_first.assert_called_once_with("AAPL", "1d")
        mock_llm.chat.assert_called_once()

        system_prompt, user_prompt = mock_llm.chat.call_args[0]
        assert "Trend Analysis" in system_prompt
        assert "Momentum Assessment" in system_prompt
        assert "Volatility Profile" in system_prompt
        assert "Support & Resistance" in system_prompt
        assert "Price Structure" in system_prompt
        assert "Trading Bias" in system_prompt
        assert "MARKET CONTEXT: AAPL" in user_prompt

    def test_empty_data_raises_value_error(self) -> None:
        mock_llm = MagicMock(spec=LLMClient)

        with patch("src.core.ai.analyst.shared_data_provider") as mock_dp:
            mock_dp.get_data_stale_first.return_value = pd.DataFrame()

            from src.core.ai.analyst import generate_full_analysis

            with pytest.raises(ValueError, match="No market data available"):
                generate_full_analysis("INVALID", "1d", mock_llm)

        mock_llm.chat.assert_not_called()

    def test_none_data_raises_value_error(self) -> None:
        mock_llm = MagicMock(spec=LLMClient)

        with patch("src.core.ai.analyst.shared_data_provider") as mock_dp:
            mock_dp.get_data_stale_first.return_value = None

            from src.core.ai.analyst import generate_full_analysis

            with pytest.raises(ValueError, match="No market data available"):
                generate_full_analysis("INVALID", "1d", mock_llm)

        mock_llm.chat.assert_not_called()

    def test_fetches_news_and_passes_to_context(self, ohlcv_df: pd.DataFrame) -> None:
        from src.models.news_schemas import NewsArticle

        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.return_value = "## Trend Analysis\nBullish with news."

        articles = [
            NewsArticle(
                title="AAPL Earnings Beat",
                description="Strong quarter.",
                published_utc="2026-03-24T10:00:00Z",
                source="Reuters",
                url="https://example.com/1",
                sentiment="positive",
                sentiment_reasoning="Strong results.",
            )
        ]

        with (
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_dp.get_data_stale_first.return_value = ohlcv_df
            mock_np.fetch_news.return_value = articles

            from src.core.ai.analyst import generate_full_analysis

            generate_full_analysis("AAPL", "1d", mock_llm)

        mock_np.fetch_news.assert_called_once_with("AAPL")
        _, user_prompt = mock_llm.chat.call_args[0]
        assert "RECENT NEWS & SENTIMENT" in user_prompt

    def test_reasoning_mode_runs_three_llm_calls(self, ohlcv_df: pd.DataFrame) -> None:
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.side_effect = ["draft report", "critique text", "final report"]

        with (
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_dp.get_data_stale_first.return_value = ohlcv_df
            mock_np.fetch_news.return_value = []

            from src.core.ai.analyst import generate_full_analysis

            result = generate_full_analysis("AAPL", "1d", mock_llm, model_mode="reasoning")

        assert result == "final report"
        assert mock_llm.chat.call_count == 3
        draft_system, draft_user = mock_llm.chat.call_args_list[0][0]
        assert "Conviction" in draft_system or "Scenarios" in draft_system

    def test_reasoning_mode_secondary_timeframe_appended(self, ohlcv_df: pd.DataFrame) -> None:
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.side_effect = ["d", "c", "f"]

        secondary = ohlcv_df.iloc[:5].copy()

        with (
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_dp.get_data_stale_first.side_effect = [ohlcv_df, secondary]
            mock_np.fetch_news.return_value = []

            from src.core.ai.analyst import generate_full_analysis

            generate_full_analysis("AAPL", "1d", mock_llm, model_mode="reasoning")

        assert mock_dp.get_data_stale_first.call_args_list[0][0] == ("AAPL", "1d")
        assert mock_dp.get_data_stale_first.call_args_list[1][0] == ("AAPL", "4H")
        _, user_prompt = mock_llm.chat.call_args_list[0][0]
        assert "SECONDARY TIMEFRAME (4H)" in user_prompt
        assert "two timeframes" in user_prompt.lower()

    def test_reasoning_critique_failure_returns_draft(self, ohlcv_df: pd.DataFrame) -> None:
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.side_effect = ["draft only", RuntimeError("critique failed")]

        with (
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_dp.get_data_stale_first.return_value = ohlcv_df
            mock_np.fetch_news.return_value = []

            from src.core.ai.analyst import generate_full_analysis

            result = generate_full_analysis("AAPL", "1d", mock_llm, model_mode="reasoning")

        assert result == "draft only"
        assert mock_llm.chat.call_count == 2

    def test_full_analysis_standard_uses_standard_prompt(self, ohlcv_df: pd.DataFrame) -> None:
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.return_value = "standard out"

        with (
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_dp.get_data_stale_first.return_value = ohlcv_df
            mock_np.fetch_news.return_value = []

            from src.core.ai.analyst import generate_full_analysis

            generate_full_analysis("AAPL", "1d", mock_llm, model_mode="standard")

        assert mock_llm.chat.call_count == 1
        system_prompt, _user_prompt = mock_llm.chat.call_args[0]
        assert "[Conviction:" not in system_prompt
        assert "## Scenarios" not in system_prompt

    def test_full_analysis_reasoning_uses_reasoning_prompt(self, ohlcv_df: pd.DataFrame) -> None:
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.side_effect = ["draft out", "critique out", "final out"]

        with (
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_dp.get_data_stale_first.return_value = ohlcv_df
            mock_np.fetch_news.return_value = []

            from src.core.ai.analyst import generate_full_analysis

            generate_full_analysis("AAPL", "1d", mock_llm, model_mode="reasoning")

        assert mock_llm.chat.call_count == 3
        first_system, _first_user = mock_llm.chat.call_args_list[0][0]
        assert "## Scenarios" in first_system

    def test_full_analysis_reasoning_falls_back_on_critique_failure(
        self, ohlcv_df: pd.DataFrame
    ) -> None:
        import openai as openai_sdk

        mock_llm = MagicMock(spec=LLMClient)
        draft_text = "draft from first pass"
        mock_llm.chat.side_effect = [
            draft_text,
            openai_sdk.APIError("simulated critique failure", MagicMock(), body=None),
        ]

        with (
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_dp.get_data_stale_first.return_value = ohlcv_df
            mock_np.fetch_news.return_value = []

            from src.core.ai.analyst import generate_full_analysis

            result = generate_full_analysis("AAPL", "1d", mock_llm, model_mode="reasoning")

        assert result == draft_text
        assert mock_llm.chat.call_count == 2

    def test_full_analysis_reasoning_secondary_timeframe(self, ohlcv_df: pd.DataFrame) -> None:
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.side_effect = ["d", "c", "f"]

        secondary = ohlcv_df.iloc[:5].copy()

        with (
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_dp.get_data_stale_first.side_effect = [ohlcv_df, secondary]
            mock_np.fetch_news.return_value = []

            from src.core.ai.analyst import generate_full_analysis

            generate_full_analysis("AAPL", "1D", mock_llm, model_mode="reasoning")

        _sys, user_prompt = mock_llm.chat.call_args_list[0][0]
        assert "SECONDARY TIMEFRAME" in user_prompt

    def test_full_analysis_reasoning_no_secondary_data(self, ohlcv_df: pd.DataFrame) -> None:
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.side_effect = ["d", "c", "f"]

        with (
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_dp.get_data_stale_first.side_effect = [ohlcv_df, None]
            mock_np.fetch_news.return_value = []

            from src.core.ai.analyst import generate_full_analysis

            generate_full_analysis("AAPL", "1d", mock_llm, model_mode="reasoning")

        _sys, user_prompt = mock_llm.chat.call_args_list[0][0]
        assert "SECONDARY TIMEFRAME" not in user_prompt


# ──────────────────────────────────────────────────────────────────────
# /ai/full-analysis endpoint
# ──────────────────────────────────────────────────────────────────────


class TestFullAnalysisEndpoint:
    """Test the /ai/full-analysis FastAPI endpoint using TestClient."""

    def test_returns_503_when_ai_disabled(self) -> None:
        with patch("src.routers.ai.settings") as mock_settings:
            mock_settings.AI_ENABLED = False
            client = _make_test_client()
            response = client.post(
                "/ai/full-analysis",
                json={"symbol": "AAPL", "timeframe": "1d"},
            )

        assert response.status_code == 503
        assert "not enabled" in response.json()["detail"]

    def test_returns_200_with_correct_shape(self, ohlcv_df: pd.DataFrame) -> None:
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.return_value = (
            "## Trend Analysis\nBullish.\n"
            "## Momentum Assessment\nNeutral.\n"
            "## Volatility Profile\nLow.\n"
            "## Support & Resistance\n185 support.\n"
            "## Price Structure\nHigher highs.\n"
            "## Trading Bias\nBullish, High conviction."
        )

        with (
            patch("src.routers.ai.settings") as mock_settings,
            patch("src.routers.ai.create_llm_client", return_value=mock_llm),
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_settings.AI_ENABLED = True
            mock_dp.get_data_stale_first.return_value = ohlcv_df
            mock_np.fetch_news.return_value = []

            client = _make_test_client()
            response = client.post(
                "/ai/full-analysis",
                json={"symbol": "AAPL", "timeframe": "1d"},
            )

        assert response.status_code == 200
        body = response.json()
        assert body["symbol"] == "AAPL"
        assert body["timeframe"] == "1d"
        assert "Trend Analysis" in body["analysis"]

    def test_returns_404_when_no_data(self) -> None:
        mock_llm = MagicMock(spec=LLMClient)

        with (
            patch("src.routers.ai.settings") as mock_settings,
            patch("src.routers.ai.create_llm_client", return_value=mock_llm),
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_settings.AI_ENABLED = True
            mock_dp.get_data_stale_first.return_value = pd.DataFrame()
            mock_np.fetch_news.return_value = []

            client = _make_test_client()
            response = client.post(
                "/ai/full-analysis",
                json={"symbol": "ZZZZ", "timeframe": "1d"},
            )

        assert response.status_code == 404

    def test_returns_502_on_openai_error(self, ohlcv_df: pd.DataFrame) -> None:
        import openai as openai_sdk

        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.side_effect = openai_sdk.APIConnectionError(request=MagicMock())

        with (
            patch("src.routers.ai.settings") as mock_settings,
            patch("src.routers.ai.create_llm_client", return_value=mock_llm),
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_settings.AI_ENABLED = True
            mock_dp.get_data_stale_first.return_value = ohlcv_df
            mock_np.fetch_news.return_value = []

            client = _make_test_client()
            response = client.post(
                "/ai/full-analysis",
                json={"symbol": "AAPL", "timeframe": "1d"},
            )

        assert response.status_code == 502

    def test_default_timeframe_is_1d(self, ohlcv_df: pd.DataFrame) -> None:
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.return_value = "## Trend Analysis\nTest."

        with (
            patch("src.routers.ai.settings") as mock_settings,
            patch("src.routers.ai.create_llm_client", return_value=mock_llm),
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_settings.AI_ENABLED = True
            mock_dp.get_data_stale_first.return_value = ohlcv_df
            mock_np.fetch_news.return_value = []

            client = _make_test_client()
            response = client.post(
                "/ai/full-analysis",
                json={"symbol": "AAPL"},
            )

        assert response.status_code == 200
        assert response.json()["timeframe"] == "1d"

    def test_reasoning_without_xai_key_returns_400(self) -> None:
        with patch("src.routers.ai.settings") as mock_settings:
            mock_settings.AI_ENABLED = True
            mock_settings.XAI_API_KEY = ""
            mock_settings.AI_REASONING_MODEL = "grok-2"

            client = _make_test_client()
            response = client.post(
                "/ai/full-analysis",
                json={"symbol": "AAPL", "timeframe": "1d", "model_mode": "reasoning"},
            )

        assert response.status_code == 400
        assert "XAI_API_KEY" in response.json()["detail"]

    def test_reasoning_without_reasoning_model_returns_400(self) -> None:
        with patch("src.routers.ai.settings") as mock_settings:
            mock_settings.AI_ENABLED = True
            mock_settings.XAI_API_KEY = "xai-key"
            mock_settings.AI_REASONING_MODEL = ""

            client = _make_test_client()
            response = client.post(
                "/ai/full-analysis",
                json={"symbol": "AAPL", "timeframe": "1d", "model_mode": "reasoning"},
            )

        assert response.status_code == 400
        assert "AI_REASONING_MODEL" in response.json()["detail"]

    def test_reasoning_uses_reasoning_client_and_passes_model_mode(
        self, ohlcv_df: pd.DataFrame
    ) -> None:
        mock_llm = MagicMock(spec=LLMClient)
        mock_llm.chat.side_effect = ["draft", "crit", "final"]

        with (
            patch("src.routers.ai.settings") as mock_settings,
            patch("src.routers.ai.create_reasoning_llm_client", return_value=mock_llm) as mock_create_r,
            patch("src.routers.ai.create_llm_client") as mock_create_std,
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_settings.AI_ENABLED = True
            mock_settings.XAI_API_KEY = "xai-key"
            mock_settings.AI_REASONING_MODEL = "grok-2"
            mock_dp.get_data_stale_first.return_value = ohlcv_df
            mock_np.fetch_news.return_value = []

            client = _make_test_client()
            response = client.post(
                "/ai/full-analysis",
                json={"symbol": "AAPL", "timeframe": "1d", "model_mode": "reasoning"},
            )

        assert response.status_code == 200
        assert response.json()["analysis"] == "final"
        mock_create_r.assert_called_once()
        mock_create_std.assert_not_called()

    def test_router_full_analysis_reasoning_missing_xai_key(self) -> None:
        with patch("src.routers.ai.settings") as mock_settings:
            mock_settings.AI_ENABLED = True
            mock_settings.XAI_API_KEY = ""
            mock_settings.AI_REASONING_MODEL = "grok-2"

            client = _make_test_client()
            response = client.post(
                "/ai/full-analysis",
                json={"symbol": "AAPL", "timeframe": "1D", "model_mode": "reasoning"},
            )

        assert response.status_code == 400
