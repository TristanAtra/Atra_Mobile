"""Tests for POST /ai/agent model_mode (standard vs reasoning)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from src.models.ai_schemas import AgentResponse


def test_reasoning_without_xai_key_returns_400() -> None:
    from api import app

    client = TestClient(app, raise_server_exceptions=False)

    with patch("src.routers.ai.settings") as mock_settings:
        mock_settings.AI_ENABLED = True
        mock_settings.XAI_API_KEY = ""
        mock_settings.AI_REASONING_MODEL = "grok-3-mini"

        with patch("src.middleware.auth._decode_jwt", return_value={"sub": "user-1"}):
            response = client.post(
                "/ai/agent",
                json={
                    "symbol": "AAPL",
                    "timeframe": "1d",
                    "goal": "Summarize the trend",
                    "model_mode": "reasoning",
                },
                headers={"Authorization": "Bearer fake"},
            )

    assert response.status_code == 400
    detail = response.json().get("detail", "")
    assert "XAI_API_KEY" in detail or "GROK_API_KEY" in detail


def test_reasoning_without_model_id_returns_400() -> None:
    from api import app

    client = TestClient(app, raise_server_exceptions=False)

    with patch("src.routers.ai.settings") as mock_settings:
        mock_settings.AI_ENABLED = True
        mock_settings.XAI_API_KEY = "xai-key"
        mock_settings.AI_REASONING_MODEL = ""

        with patch("src.middleware.auth._decode_jwt", return_value={"sub": "user-1"}):
            response = client.post(
                "/ai/agent",
                json={
                    "symbol": "AAPL",
                    "timeframe": "1d",
                    "goal": "Summarize the trend",
                    "model_mode": "reasoning",
                },
                headers={"Authorization": "Bearer fake"},
            )

    assert response.status_code == 400
    assert "AI_REASONING_MODEL" in response.json().get("detail", "")


def test_reasoning_passes_model_mode_to_run_agent() -> None:
    from api import app

    client = TestClient(app, raise_server_exceptions=False)

    with patch("src.routers.ai.settings") as mock_settings:
        mock_settings.AI_ENABLED = True
        mock_settings.XAI_API_KEY = "xai-key"
        mock_settings.AI_REASONING_MODEL = "grok-3-mini"

        with patch("src.routers.ai.create_llm_client") as mock_create:
            fake_llm = MagicMock()
            fake_llm.chat.return_value = "YES"
            mock_create.return_value = fake_llm

            with patch("src.routers.ai.run_agent") as mock_run:
                mock_run.return_value = AgentResponse(
                    symbol="AAPL",
                    timeframe="1d",
                    response="ok",
                    tool_calls_made=[],
                    backtest_results=[],
                    iterations=1,
                    log_id=None,
                )
                with patch("src.middleware.auth._decode_jwt", return_value={"sub": "user-1"}):
                    client.post(
                        "/ai/agent",
                        json={
                            "symbol": "AAPL",
                            "timeframe": "1d",
                            "goal": "What is the RSI on AAPL?",
                            "model_mode": "reasoning",
                        },
                        headers={"Authorization": "Bearer fake"},
                    )

                mock_run.assert_called_once()
                assert mock_run.call_args.kwargs.get("model_mode") == "reasoning"
