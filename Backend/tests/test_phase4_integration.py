"""
Phase 4 integration tests: multi-turn /ai/ask, profile-aware prompts,
and full-analysis profile injection.

Never calls real LLM APIs — all LLM interactions are mocked.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from src.core.ai.llm_client import LLMClient
from src.models.user_profile import UserProfile

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def ohlcv_df() -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=60, freq="D")
    return pd.DataFrame(
        {
            "open": [100.0] * 60,
            "high": [105.0] * 60,
            "low": [95.0] * 60,
            "close": [102.0] * 60,
            "volume": [1_000_000] * 60,
        },
        index=dates,
    )


@pytest.fixture()
def mock_llm() -> MagicMock:
    llm = MagicMock(spec=LLMClient)
    llm.chat.return_value = "Mocked answer."
    llm.chat_with_history.return_value = "Mocked history answer."
    return llm


# ---------------------------------------------------------------------------
# LLMClient multi-turn
# ---------------------------------------------------------------------------


class TestLLMClientMultiTurn:
    """chat() now delegates to chat_with_history; both are tested here."""

    def test_chat_with_history_passes_history_and_new_message(self) -> None:
        from src.core.ai.llm_client import OpenAIClient

        with patch("src.core.ai.llm_client.openai.OpenAI") as mock_openai_cls:
            mock_client = MagicMock()
            mock_openai_cls.return_value = mock_client
            mock_client.chat.completions.create.return_value.choices = [
                MagicMock(message=MagicMock(content="Result"))
            ]

            client = OpenAIClient(api_key="test-key", model="gpt-4o-mini")
            history = [
                {"role": "user", "content": "What is the trend?"},
                {"role": "assistant", "content": "Bullish."},
            ]
            result = client.chat_with_history("System prompt", history, "Follow-up?")

        assert result == "Result"
        create_call = mock_client.chat.completions.create.call_args
        messages = create_call.kwargs["messages"]
        assert messages[0] == {"role": "system", "content": "System prompt"}
        assert messages[1] == {"role": "user", "content": "What is the trend?"}
        assert messages[2] == {"role": "assistant", "content": "Bullish."}
        assert messages[3] == {"role": "user", "content": "Follow-up?"}

    def test_history_is_trimmed_to_last_10_turns(self) -> None:
        from src.core.ai.llm_client import OpenAIClient

        with patch("src.core.ai.llm_client.openai.OpenAI") as mock_openai_cls:
            mock_client = MagicMock()
            mock_openai_cls.return_value = mock_client
            mock_client.chat.completions.create.return_value.choices = [
                MagicMock(message=MagicMock(content="ok"))
            ]

            client = OpenAIClient(api_key="k", model="m")
            history = [{"role": "user", "content": str(i)} for i in range(15)]
            client.chat_with_history("sys", history, "new")

        messages = mock_client.chat.completions.create.call_args.kwargs["messages"]
        # system + last 10 + new = 12
        assert len(messages) == 12
        assert messages[1]["content"] == "5"

    def test_chat_delegates_to_chat_with_history(self) -> None:
        from src.core.ai.llm_client import OpenAIClient

        with patch("src.core.ai.llm_client.openai.OpenAI") as mock_openai_cls:
            mock_client = MagicMock()
            mock_openai_cls.return_value = mock_client
            mock_client.chat.completions.create.return_value.choices = [
                MagicMock(message=MagicMock(content="simple"))
            ]

            client = OpenAIClient(api_key="k", model="m")
            result = client.chat("system", "user msg")

        assert result == "simple"
        messages = mock_client.chat.completions.create.call_args.kwargs["messages"]
        assert len(messages) == 2


# ---------------------------------------------------------------------------
# ask_chart_question multi-turn
# ---------------------------------------------------------------------------


class TestAskChartMultiTurn:
    def test_single_turn_uses_chat(self, ohlcv_df: pd.DataFrame, mock_llm: MagicMock) -> None:
        with (
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
            patch("src.core.ai.analyst.is_finance_related_question", return_value=True),
        ):
            mock_dp.get_data_stale_first.return_value = ohlcv_df
            mock_np.fetch_news.return_value = []

            from src.core.ai.analyst import ask_chart_question

            result = ask_chart_question("AAPL", "1d", "What is the RSI?", mock_llm)

        assert result == "Mocked answer."
        mock_llm.chat.assert_called_once()
        mock_llm.chat_with_history.assert_not_called()

    def test_multi_turn_uses_chat_with_history(
        self, ohlcv_df: pd.DataFrame, mock_llm: MagicMock
    ) -> None:
        history = [
            {"role": "user", "content": "What is support?"},
            {"role": "assistant", "content": "Around 100."},
        ]

        with (
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
            patch("src.core.ai.analyst.is_finance_related_question", return_value=True),
        ):
            mock_dp.get_data_stale_first.return_value = ohlcv_df
            mock_np.fetch_news.return_value = []

            from src.core.ai.analyst import ask_chart_question

            result = ask_chart_question(
                "AAPL", "1d", "Is that level holding?", mock_llm, conversation_history=history
            )

        assert result == "Mocked history answer."
        mock_llm.chat_with_history.assert_called_once()
        mock_llm.chat.assert_not_called()
        _, passed_history, _ = mock_llm.chat_with_history.call_args[0]
        assert passed_history == history


# ---------------------------------------------------------------------------
# Profile injection into prompts
# ---------------------------------------------------------------------------


class TestProfilePromptInjection:
    def test_build_user_context_block_returns_empty_for_none(self) -> None:
        from src.core.ai.prompts import build_user_context_block

        assert build_user_context_block(None) == ""

    def test_build_user_context_block_formats_profile(self) -> None:
        from src.core.ai.prompts import build_user_context_block

        profile = UserProfile(
            experience_level="beginner",
            trading_style="swing",
            risk_tolerance="low",
            communication_tone="casual",
        )
        block = build_user_context_block(profile)
        assert "## User Context" in block
        assert "beginner" in block
        assert "swing trading" in block
        assert "low" in block
        assert "casual" in block

    def test_get_qa_prompt_prepends_profile(self) -> None:
        from src.core.ai.prompts import get_qa_prompt

        profile = UserProfile(experience_level="advanced")
        prompt_with = get_qa_prompt(profile=profile)
        prompt_without = get_qa_prompt(profile=None)

        assert len(prompt_with) > len(prompt_without)
        assert "advanced" in prompt_with
        assert "advanced" not in prompt_without

    def test_get_full_analysis_prompt_prepends_profile(self) -> None:
        from src.core.ai.prompts import get_full_analysis_prompt

        profile = UserProfile(communication_tone="professional")
        prompt_with = get_full_analysis_prompt(profile=profile)
        prompt_without = get_full_analysis_prompt(profile=None)

        assert "professional" in prompt_with
        assert "professional" not in prompt_without
        assert "Trend Analysis" in prompt_with

    def test_get_full_analysis_prompt_reasoning_mode(self) -> None:
        from src.core.ai.prompts import get_full_analysis_prompt

        prompt = get_full_analysis_prompt(profile=None, model_mode="reasoning")

        assert "## Trend Analysis [Conviction:" in prompt
        assert "## Scenarios" in prompt
        assert "## Contrarian View" in prompt
        assert "FULL_ANALYSIS_REASONING" not in prompt  # constant name not leaked
        assert "peer critique" not in prompt.lower()  # critique/refine are separate constants

    def test_generate_full_analysis_passes_profile_to_prompt(
        self, ohlcv_df: pd.DataFrame, mock_llm: MagicMock
    ) -> None:
        profile = UserProfile(experience_level="beginner")

        with (
            patch("src.core.ai.analyst.shared_data_provider") as mock_dp,
            patch("src.core.ai.analyst.shared_news_provider") as mock_np,
        ):
            mock_dp.get_data_stale_first.return_value = ohlcv_df
            mock_np.fetch_news.return_value = []

            from src.core.ai.analyst import generate_full_analysis

            generate_full_analysis("AAPL", "1d", mock_llm, profile=profile)

        system_prompt = mock_llm.chat.call_args[0][0]
        assert "beginner" in system_prompt
        assert "Trend Analysis" in system_prompt
