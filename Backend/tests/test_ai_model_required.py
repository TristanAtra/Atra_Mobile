"""Ensure AI_STANDARD_MODEL is required when using OpenAI-backed paths (no silent default)."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from src.core.ai.llm_client import create_llm_client, create_reasoning_llm_client


def test_create_llm_client_requires_standard_model() -> None:
    with patch("src.core.ai.llm_client.settings") as mock_settings:
        mock_settings.OPENAI_API_KEY = "sk-test"
        mock_settings.AI_STANDARD_MODEL = ""

        with pytest.raises(ValueError, match="AI_STANDARD_MODEL is not set"):
            create_llm_client()


def test_create_llm_client_ok_when_model_set() -> None:
    with patch("src.core.ai.llm_client.settings") as mock_settings:
        mock_settings.OPENAI_API_KEY = "sk-test"
        mock_settings.AI_STANDARD_MODEL = "gpt-4o"

        with patch("src.core.ai.llm_client.openai.OpenAI"):
            client = create_llm_client()

        assert client is not None


def test_create_reasoning_llm_client_requires_xai_key() -> None:
    with patch("src.core.ai.llm_client.settings") as mock_settings:
        mock_settings.XAI_API_KEY = ""
        mock_settings.AI_REASONING_MODEL = "grok-2"

        with pytest.raises(ValueError, match="Reasoning mode requires XAI_API_KEY"):
            create_reasoning_llm_client()


def test_create_reasoning_llm_client_requires_reasoning_model() -> None:
    with patch("src.core.ai.llm_client.settings") as mock_settings:
        mock_settings.XAI_API_KEY = "xai-test"
        mock_settings.AI_REASONING_MODEL = ""

        with pytest.raises(ValueError, match="AI_REASONING_MODEL is not set"):
            create_reasoning_llm_client()


def test_create_reasoning_llm_client_passes_base_url() -> None:
    with patch("src.core.ai.llm_client.settings") as mock_settings:
        mock_settings.XAI_API_KEY = "xai-test"
        mock_settings.AI_REASONING_MODEL = "grok-2"
        mock_settings.XAI_API_BASE = "https://api.x.ai/v1"

        with patch("src.core.ai.llm_client.openai.OpenAI") as mock_openai:
            client = create_reasoning_llm_client()

        assert client is not None
        mock_openai.assert_called_once_with(
            api_key="xai-test",
            base_url="https://api.x.ai/v1",
        )


def test_execute_agent_standard_requires_standard_model() -> None:
    from src.core.ai.executor import execute_agent

    with patch("src.core.ai.executor.settings") as mock_settings:
        mock_settings.OPENAI_API_KEY = "sk-test"
        mock_settings.AI_STANDARD_MODEL = ""
        mock_settings.AI_TEMPERATURE = 0.3
        mock_settings.AI_AGENT_TIMEOUT_SECONDS = 180
        mock_settings.AI_AGENT_REASONING_TIMEOUT_SECONDS = 300

        with pytest.raises(ValueError, match="AI_STANDARD_MODEL is not set"):
            execute_agent("AAPL", "1d", "Hi", model_mode="standard")
