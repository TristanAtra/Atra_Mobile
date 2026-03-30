"""
Tests for AI question logging (Phase 2).

Covers:
- question_logger: logs row, returns id, swallows errors gracefully
- /ai/feedback: returns 404 for unknown log_id, 503 when Supabase is absent
- /ai/ask: log_id field present in response (None when no Supabase)
- /ai/agent: log_id field present in response (None when no Supabase)
- Logging failure does not fail the main AI request
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

# ---------------------------------------------------------------------------
# question_logger unit tests
# ---------------------------------------------------------------------------


class TestLogAiQuestion:
    def test_returns_none_when_no_client(self) -> None:
        from src.core.ai.question_logger import log_ai_question

        result = log_ai_question(
            supabase_client=None,
            user_id="user-1",
            question="What is the trend?",
            symbol="AAPL",
            timeframe="1d",
            endpoint="/ai/ask",
        )
        assert result is None

    def test_returns_id_on_success(self) -> None:
        mock_client = MagicMock()
        mock_client.table.return_value.insert.return_value.execute.return_value.data = [
            {"id": "abc-123"}
        ]

        from src.core.ai.question_logger import log_ai_question

        result = log_ai_question(
            supabase_client=mock_client,
            user_id="user-1",
            question="What is the trend?",
            symbol="AAPL",
            timeframe="1d",
            endpoint="/ai/ask",
        )
        assert result == "abc-123"
        mock_client.table.assert_called_once_with("ai_question_log")

    def test_returns_none_on_insert_failure(self) -> None:
        mock_client = MagicMock()
        mock_client.table.return_value.insert.return_value.execute.side_effect = RuntimeError(
            "Network error"
        )

        from src.core.ai.question_logger import log_ai_question

        result = log_ai_question(
            supabase_client=mock_client,
            user_id="user-1",
            question="What is the trend?",
            symbol="AAPL",
            timeframe="1d",
            endpoint="/ai/ask",
        )
        assert result is None

    def test_string_market_context_wrapped_in_dict(self) -> None:
        mock_client = MagicMock()
        mock_client.table.return_value.insert.return_value.execute.return_value.data = [
            {"id": "xyz"}
        ]

        from src.core.ai.question_logger import log_ai_question

        log_ai_question(
            supabase_client=mock_client,
            user_id="user-1",
            question="What is the RSI?",
            symbol="AAPL",
            timeframe="1d",
            endpoint="/ai/ask",
            market_context="MARKET CONTEXT: AAPL (1d)\n...",
        )

        insert_call = mock_client.table.return_value.insert.call_args[0][0]
        assert "market_context" in insert_call
        assert "formatted" in insert_call["market_context"]

    def test_empty_string_context_excluded(self) -> None:
        mock_client = MagicMock()
        mock_client.table.return_value.insert.return_value.execute.return_value.data = [
            {"id": "xyz"}
        ]

        from src.core.ai.question_logger import log_ai_question

        log_ai_question(
            supabase_client=mock_client,
            user_id="user-1",
            question="What is the RSI?",
            symbol="AAPL",
            timeframe="1d",
            endpoint="/ai/ask",
            market_context="",
        )

        insert_call = mock_client.table.return_value.insert.call_args[0][0]
        assert "market_context" not in insert_call

    def test_dict_market_context_passthrough(self) -> None:
        mock_client = MagicMock()
        mock_client.table.return_value.insert.return_value.execute.return_value.data = [
            {"id": "xyz"}
        ]

        from src.core.ai.question_logger import log_ai_question

        log_ai_question(
            supabase_client=mock_client,
            user_id="user-1",
            question="Goal text",
            symbol="AAPL",
            timeframe="1d",
            endpoint="/ai/agent",
            market_context={"model_mode": "reasoning"},
        )

        insert_call = mock_client.table.return_value.insert.call_args[0][0]
        assert insert_call["market_context"] == {"model_mode": "reasoning"}


# ---------------------------------------------------------------------------
# /ai/feedback endpoint tests
# ---------------------------------------------------------------------------


class TestAiFeedbackEndpoint:
    def _make_client(self):
        from fastapi.testclient import TestClient

        from api import app

        return TestClient(app, raise_server_exceptions=False)

    def test_returns_503_when_supabase_not_configured(self) -> None:
        client = self._make_client()

        with (
            patch("src.routers.ai._supabase_client", None),
            patch("src.middleware.auth._decode_jwt", return_value={"sub": "user-1"}),
        ):
            response = client.post(
                "/ai/feedback",
                json={"log_id": "some-uuid", "rating": True},
                headers={"Authorization": "Bearer fake"},
            )

        assert response.status_code == 503

    def test_returns_404_for_unknown_log_id(self) -> None:
        client = self._make_client()

        mock_supabase = MagicMock()
        mock_supabase.table.return_value.update.return_value.eq.return_value.eq.return_value.execute.return_value.data = []

        with (
            patch("src.routers.ai._supabase_client", mock_supabase),
            patch("src.middleware.auth._decode_jwt", return_value={"sub": "user-1"}),
        ):
            response = client.post(
                "/ai/feedback",
                json={"log_id": "nonexistent-id", "rating": False},
                headers={"Authorization": "Bearer fake"},
            )

        assert response.status_code == 404

    def test_returns_204_on_success(self) -> None:
        client = self._make_client()

        mock_supabase = MagicMock()
        mock_supabase.table.return_value.update.return_value.eq.return_value.eq.return_value.execute.return_value.data = [
            {"id": "real-uuid", "thumbs_up": True}
        ]

        with (
            patch("src.routers.ai._supabase_client", mock_supabase),
            patch("src.middleware.auth._decode_jwt", return_value={"sub": "user-1"}),
        ):
            response = client.post(
                "/ai/feedback",
                json={"log_id": "real-uuid", "rating": True},
                headers={"Authorization": "Bearer fake"},
            )

        assert response.status_code == 204

    def test_filters_by_user_id(self) -> None:
        """Ensure the update query includes user_id so users cannot rate others' logs."""
        client = self._make_client()

        mock_supabase = MagicMock()
        eq_chain = mock_supabase.table.return_value.update.return_value.eq.return_value.eq.return_value
        eq_chain.execute.return_value.data = [{"id": "real-uuid", "thumbs_up": False}]

        with (
            patch("src.routers.ai._supabase_client", mock_supabase),
            patch("src.middleware.auth._decode_jwt", return_value={"sub": "user-abc"}),
        ):
            client.post(
                "/ai/feedback",
                json={"log_id": "real-uuid", "rating": False},
                headers={"Authorization": "Bearer fake"},
            )

        second_eq_call = mock_supabase.table.return_value.update.return_value.eq.return_value.eq.call_args
        assert second_eq_call[0][0] == "user_id"
        assert second_eq_call[0][1] == "user-abc"


# ---------------------------------------------------------------------------
# /ai/ask: log_id in response, logging failure does not fail request
# ---------------------------------------------------------------------------


class TestAiAskLogging:
    def test_log_id_present_in_response_shape(self) -> None:
        """AskChartResponse model must include log_id field (may be None)."""
        from src.routers.ai import AskChartResponse

        resp = AskChartResponse(
            symbol="AAPL",
            timeframe="1d",
            question="Is RSI overbought?",
            answer="RSI is 72, borderline overbought.",
            log_id="some-id",
        )
        assert resp.log_id == "some-id"

    def test_log_id_defaults_to_none(self) -> None:
        from src.routers.ai import AskChartResponse

        resp = AskChartResponse(
            symbol="AAPL",
            timeframe="1d",
            question="Is RSI overbought?",
            answer="RSI is 72.",
        )
        assert resp.log_id is None

    def test_logging_failure_does_not_fail_ask(self) -> None:
        """If Supabase insert fails, the /ai/ask response should still succeed."""
        from fastapi.testclient import TestClient

        from api import app

        client = TestClient(app, raise_server_exceptions=False)

        mock_supabase = MagicMock()
        mock_supabase.table.return_value.insert.return_value.execute.side_effect = RuntimeError(
            "Supabase down"
        )

        fake_llm = MagicMock()
        fake_llm.chat.return_value = "RSI is at 55, neutral."

        with (
            patch("src.routers.ai.settings") as mock_settings,
            patch("src.routers.ai.create_llm_client", return_value=fake_llm),
            patch("src.routers.ai._supabase_client", mock_supabase),
            patch("src.middleware.auth._decode_jwt", return_value={"sub": "user-1"}),
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            import numpy as np
            import pandas as pd

            n = 50
            base = 100.0
            close = base + np.cumsum(np.random.randn(n) * 0.5)
            df = pd.DataFrame(
                {
                    "open": close,
                    "high": close + 0.5,
                    "low": close - 0.5,
                    "close": close,
                    "volume": [1000.0] * n,
                },
                index=pd.date_range("2024-01-01", periods=n, freq="D"),
            )
            mock_dp.get_data_stale_first.return_value = df
            mock_np.fetch_news.return_value = []
            mock_settings.AI_ENABLED = True

            response = client.post(
                "/ai/ask",
                json={"symbol": "AAPL", "timeframe": "1d", "question": "What is the trend now?"},
                headers={"Authorization": "Bearer fake"},
            )

        assert response.status_code == 200
        body = response.json()
        assert "answer" in body


# ---------------------------------------------------------------------------
# /ai/agent: log_id in response schema
# ---------------------------------------------------------------------------


class TestAgentResponseLogId:
    def test_agent_response_has_log_id_field(self) -> None:
        from src.models.ai_schemas import AgentResponse

        resp = AgentResponse(
            symbol="AAPL",
            timeframe="1d",
            response="Analysis complete.",
            log_id="log-uuid",
        )
        assert resp.log_id == "log-uuid"

    def test_agent_response_log_id_defaults_none(self) -> None:
        from src.models.ai_schemas import AgentResponse

        resp = AgentResponse(
            symbol="AAPL",
            timeframe="1d",
            response="Analysis complete.",
        )
        assert resp.log_id is None
