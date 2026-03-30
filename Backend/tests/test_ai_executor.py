"""
Tests for the AI agent executor.
Mocks the OpenAI SDK to simulate the tool-calling loop without real API calls.
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from src.core.ai.executor import (
    MAX_ITERATIONS,
    _build_initial_messages,
    _describe_backtest,
    _execute_tool,
    _is_backtest_result,
    _resolve_agent_llm,
    execute_agent,
)

# ---------------------------------------------------------------------------
# Helpers to build mock OpenAI responses
# ---------------------------------------------------------------------------


def _make_text_response(content: str) -> MagicMock:
    """Mock an OpenAI response with plain text (no tool calls)."""
    message = SimpleNamespace(
        content=content,
        tool_calls=None,
    )
    choice = SimpleNamespace(message=message)
    response = MagicMock()
    response.choices = [choice]
    return response


def _make_tool_call_response(
    tool_calls: list[tuple[str, str, dict]],
    content: str = "",
) -> MagicMock:
    """Mock an OpenAI response that requests tool calls.

    Args:
        tool_calls: List of (call_id, function_name, arguments_dict).
        content: Optional assistant text alongside tool calls.
    """
    tc_objects = []
    for call_id, func_name, args in tool_calls:
        tc = SimpleNamespace(
            id=call_id,
            function=SimpleNamespace(
                name=func_name,
                arguments=json.dumps(args),
            ),
        )
        tc_objects.append(tc)

    message = SimpleNamespace(content=content, tool_calls=tc_objects)
    choice = SimpleNamespace(message=message)
    response = MagicMock()
    response.choices = [choice]
    return response


# ---------------------------------------------------------------------------
# _build_initial_messages
# ---------------------------------------------------------------------------


class TestBuildInitialMessages:
    def test_basic_structure(self):
        messages = _build_initial_messages("AAPL", "1d", "Analyze this chart", None)

        assert messages[0]["role"] == "system"
        assert "trading analyst" in messages[0]["content"].lower()
        assert messages[-1]["role"] == "user"
        assert "Default symbol: AAPL" in messages[-1]["content"]
        assert "Default timeframe: 1d" in messages[-1]["content"]
        assert "Analyze this chart" in messages[-1]["content"]
        assert "USO" in messages[-1]["content"]

    def test_with_conversation_history(self):
        history = [
            {"role": "user", "content": "What is the trend?"},
            {"role": "assistant", "content": "The trend is bullish."},
        ]
        messages = _build_initial_messages("AAPL", "1d", "Now suggest a strategy", history)

        assert len(messages) == 4  # system + 2 history + user goal
        assert messages[1]["content"] == "What is the trend?"
        assert messages[2]["content"] == "The trend is bullish."

    def test_skips_empty_history_messages(self):
        history = [
            {"role": "user", "content": ""},
            {"role": "assistant", "content": "Answer"},
        ]
        messages = _build_initial_messages("AAPL", "1d", "Goal", history)

        assert len(messages) == 3  # system + 1 valid history + user goal


# ---------------------------------------------------------------------------
# _execute_tool
# ---------------------------------------------------------------------------


class TestExecuteTool:
    def test_known_tool(self):
        with patch("src.core.ai.executor.TOOL_FUNCTIONS", {"list_strategies": lambda: {"strategies": []}}):
            result, error = _execute_tool("list_strategies", {})

        assert error is None
        assert "strategies" in result

    def test_unknown_tool(self):
        result, error = _execute_tool("nonexistent_tool", {})

        assert error is not None
        assert "Unknown tool" in error

    def test_invalid_arguments(self):
        def strict_func(required_arg: str) -> dict:
            return {"value": required_arg}

        with patch("src.core.ai.executor.TOOL_FUNCTIONS", {"strict_func": strict_func}):
            result, error = _execute_tool("strict_func", {"wrong_arg": "value"})

        assert error is not None
        assert "Invalid arguments" in error

    def test_tool_returning_error_dict(self):
        def failing_tool() -> dict:
            return {"error": "Something went wrong"}

        with patch("src.core.ai.executor.TOOL_FUNCTIONS", {"failing_tool": failing_tool}):
            result, error = _execute_tool("failing_tool", {})

        assert error == "Something went wrong"


# ---------------------------------------------------------------------------
# _is_backtest_result
# ---------------------------------------------------------------------------


class TestIsBacktestResult:
    def test_valid_backtest_result(self):
        result = {
            "total_trades": 10,
            "win_rate": 60.0,
            "total_return": 12.5,
            "max_drawdown": 5.0,
            "sharpe_ratio": 1.8,
            "profit_factor": 1.6,
        }
        assert _is_backtest_result(result) is True

    def test_error_result(self):
        result = {"error": "No data"}
        assert _is_backtest_result(result) is False

    def test_partial_result(self):
        result = {"total_trades": 10, "win_rate": 60.0}
        assert _is_backtest_result(result) is False

    def test_non_dict(self):
        assert _is_backtest_result("not a dict") is False


# ---------------------------------------------------------------------------
# _describe_backtest
# ---------------------------------------------------------------------------


class TestDescribeBacktest:
    def test_legacy_strategy(self):
        desc = _describe_backtest(
            "run_backtest",
            {
                "symbol": "AAPL",
                "timeframe": "1d",
                "strategy": "ma_cross",
                "params": {"fast_period": 10, "slow_period": 30, "tp": 2.0, "sl": 1.0},
            },
        )
        assert "ma_cross" in desc
        assert "AAPL" in desc
        assert "MA(10/30)" in desc

    def test_multi_indicator(self):
        desc = _describe_backtest(
            "run_multi_indicator_backtest",
            {
                "symbol": "MSFT",
                "timeframe": "4h",
                "indicators": [{"type": "ma"}, {"type": "rsi"}],
            },
        )
        assert "multi-indicator" in desc
        assert "ma" in desc
        assert "rsi" in desc
        assert "MSFT" in desc


# ---------------------------------------------------------------------------
# execute_agent (integration with mocked OpenAI)
# ---------------------------------------------------------------------------


class TestExecuteAgent:
    @patch("src.core.ai.executor.settings")
    @patch("src.core.ai.executor.openai.OpenAI")
    def test_simple_text_response(self, mock_openai_cls, mock_settings):
        """LLM returns text directly without tool calls."""
        mock_settings.OPENAI_API_KEY = "test-key"
        mock_settings.AI_STANDARD_MODEL = "gpt-4o-mini"
        mock_settings.AI_TEMPERATURE = 0.3
        mock_settings.AI_AGENT_TIMEOUT_SECONDS = 180
        mock_settings.AI_AGENT_REASONING_TIMEOUT_SECONDS = 300

        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client
        mock_client.chat.completions.create.return_value = _make_text_response(
            "## Analysis\nAAPL shows a bullish trend."
        )

        result = execute_agent("AAPL", "1d", "Analyze this chart")

        assert "bullish" in result.response.lower()
        assert result.symbol == "AAPL"
        assert result.timeframe == "1d"
        assert result.iterations == 1
        assert len(result.tool_calls_made) == 0
        assert len(result.backtest_results) == 0

    @patch("src.core.ai.executor.settings")
    @patch("src.core.ai.executor.openai.OpenAI")
    @patch("src.core.ai.executor.TOOL_FUNCTIONS")
    def test_tool_call_then_text(self, mock_tools, mock_openai_cls, mock_settings):
        """LLM calls a tool, gets result, then returns text."""
        mock_settings.OPENAI_API_KEY = "test-key"
        mock_settings.AI_STANDARD_MODEL = "gpt-4o-mini"
        mock_settings.AI_TEMPERATURE = 0.3
        mock_settings.AI_AGENT_TIMEOUT_SECONDS = 180
        mock_settings.AI_AGENT_REASONING_TIMEOUT_SECONDS = 300

        mock_tools.__getitem__ = MagicMock(
            return_value=lambda symbol, timeframe: {
                "symbol": symbol,
                "timeframe": timeframe,
                "bars_available": 50,
                "context": "MARKET CONTEXT: AAPL (1d)\nTrend: bullish",
            }
        )
        mock_tools.get = MagicMock(
            return_value=lambda symbol, timeframe: {
                "symbol": symbol,
                "timeframe": timeframe,
                "bars_available": 50,
                "context": "MARKET CONTEXT: AAPL (1d)\nTrend: bullish",
            }
        )

        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client

        tool_call_resp = _make_tool_call_response(
            [("call-1", "get_market_context", {"symbol": "AAPL", "timeframe": "1d"})]
        )
        text_resp = _make_text_response("Based on the data, AAPL is in a bullish trend.")

        mock_client.chat.completions.create.side_effect = [tool_call_resp, text_resp]

        result = execute_agent("AAPL", "1d", "Analyze this chart")

        assert result.iterations == 2
        assert len(result.tool_calls_made) == 1
        assert result.tool_calls_made[0].tool_name == "get_market_context"
        assert result.tool_calls_made[0].success is True
        assert "bullish" in result.response.lower()

    @patch("src.core.ai.executor.settings")
    @patch("src.core.ai.executor.openai.OpenAI")
    @patch("src.core.ai.executor.TOOL_FUNCTIONS")
    def test_backtest_tool_captures_result(self, mock_tools, mock_openai_cls, mock_settings):
        """Backtest tool results are captured in backtest_results."""
        mock_settings.OPENAI_API_KEY = "test-key"
        mock_settings.AI_STANDARD_MODEL = "gpt-4o-mini"
        mock_settings.AI_TEMPERATURE = 0.3
        mock_settings.AI_AGENT_TIMEOUT_SECONDS = 180
        mock_settings.AI_AGENT_REASONING_TIMEOUT_SECONDS = 300

        backtest_metrics = {
            "total_trades": 15,
            "win_rate": 58.0,
            "total_return": 9.5,
            "max_drawdown": 6.0,
            "sharpe_ratio": 1.4,
            "profit_factor": 1.5,
            "trade_count_by_status": {"WIN": 9, "LOSS": 6},
        }

        def fake_run_backtest(**kwargs):
            return backtest_metrics

        mock_tools.get = MagicMock(return_value=fake_run_backtest)

        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client

        tool_call_resp = _make_tool_call_response(
            [("call-1", "run_backtest", {"symbol": "AAPL", "timeframe": "1d", "strategy": "ma_cross"})]
        )
        text_resp = _make_text_response("MA Cross on AAPL returned 9.5% with 58% win rate.")

        mock_client.chat.completions.create.side_effect = [tool_call_resp, text_resp]

        result = execute_agent("AAPL", "1d", "Run a backtest")

        assert len(result.backtest_results) == 1
        assert result.backtest_results[0].total_return == 9.5
        assert result.backtest_results[0].win_rate == 58.0

    @patch("src.core.ai.executor.settings")
    @patch("src.core.ai.executor.openai.OpenAI")
    @patch("src.core.ai.executor.TOOL_FUNCTIONS")
    def test_trades_stripped_from_llm_kept_in_summary(self, mock_tools, mock_openai_cls, mock_settings):
        """_trades is stripped before LLM sees the result but kept in BacktestResultSummary."""
        mock_settings.OPENAI_API_KEY = "test-key"
        mock_settings.AI_STANDARD_MODEL = "gpt-4o-mini"
        mock_settings.AI_TEMPERATURE = 0.3
        mock_settings.AI_AGENT_TIMEOUT_SECONDS = 180
        mock_settings.AI_AGENT_REASONING_TIMEOUT_SECONDS = 300

        fake_trades = [
            {
                "id": "t1",
                "entry_time": 1700000000,
                "exit_time": 1700100000,
                "entry_price": 150.0,
                "exit_price": 153.0,
                "type": "LONG",
                "size": 100,
                "pnl": 300.0,
                "pnl_percent": 2.0,
                "status": "WIN",
            },
        ]
        backtest_metrics = {
            "total_trades": 1,
            "win_rate": 100.0,
            "total_return": 3.0,
            "max_drawdown": 0.0,
            "sharpe_ratio": 2.0,
            "profit_factor": 999.0,
            "trade_count_by_status": {"WIN": 1},
            "_trades": fake_trades,
        }

        def fake_run_backtest(**kwargs):
            return dict(backtest_metrics)

        mock_tools.get = MagicMock(return_value=fake_run_backtest)

        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client

        tool_call_resp = _make_tool_call_response(
            [("call-1", "run_backtest", {"symbol": "AAPL", "timeframe": "1d", "strategy": "ma_cross"})]
        )
        text_resp = _make_text_response("Done.")

        mock_client.chat.completions.create.side_effect = [tool_call_resp, text_resp]

        result = execute_agent("AAPL", "1d", "Run a backtest")

        assert len(result.backtest_results) == 1
        assert len(result.backtest_results[0].trades) == 1
        assert result.backtest_results[0].trades[0]["id"] == "t1"

        second_call_messages = mock_client.chat.completions.create.call_args_list[1][1]["messages"]
        tool_msg = [m for m in second_call_messages if m.get("role") == "tool"]
        assert len(tool_msg) == 1
        tool_content = json.loads(tool_msg[0]["content"])
        assert "_trades" not in tool_content

    @patch("src.core.ai.executor.settings")
    @patch("src.core.ai.executor.openai.OpenAI")
    def test_max_iterations_cap(self, mock_openai_cls, mock_settings):
        """Executor stops after MAX_ITERATIONS and forces a final response."""
        mock_settings.OPENAI_API_KEY = "test-key"
        mock_settings.AI_STANDARD_MODEL = "gpt-4o-mini"
        mock_settings.AI_TEMPERATURE = 0.3
        mock_settings.AI_AGENT_TIMEOUT_SECONDS = 180
        mock_settings.AI_AGENT_REASONING_TIMEOUT_SECONDS = 300

        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client

        infinite_tool_calls = _make_tool_call_response([("call-loop", "list_strategies", {})])
        final_resp = _make_text_response("Final summary after hitting iteration cap.")

        with patch("src.core.ai.executor.TOOL_FUNCTIONS") as mock_tools:
            mock_tools.get = MagicMock(return_value=lambda: {"strategies": []})
            mock_client.chat.completions.create.side_effect = [infinite_tool_calls] * MAX_ITERATIONS + [final_resp]

            result = execute_agent("AAPL", "1d", "Keep analyzing")

        assert result.iterations == MAX_ITERATIONS
        assert "Final summary" in result.response

    @patch("src.core.ai.executor.settings")
    def test_missing_api_key(self, mock_settings):
        """Raises ValueError when OPENAI_API_KEY is not set."""
        mock_settings.OPENAI_API_KEY = ""

        with pytest.raises(ValueError, match="OPENAI_API_KEY"):
            execute_agent("AAPL", "1d", "Analyze")

    @patch("src.core.ai.executor.settings")
    @patch("src.core.ai.executor.openai.OpenAI")
    def test_conversation_history_passed_through(self, mock_openai_cls, mock_settings):
        """Conversation history is included in the messages sent to the LLM."""
        mock_settings.OPENAI_API_KEY = "test-key"
        mock_settings.AI_STANDARD_MODEL = "gpt-4o-mini"
        mock_settings.AI_TEMPERATURE = 0.3
        mock_settings.AI_AGENT_TIMEOUT_SECONDS = 180
        mock_settings.AI_AGENT_REASONING_TIMEOUT_SECONDS = 300

        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client
        mock_client.chat.completions.create.return_value = _make_text_response("Follow-up answer.")

        history = [
            {"role": "user", "content": "What is the trend?"},
            {"role": "assistant", "content": "Bullish."},
        ]

        result = execute_agent("AAPL", "1d", "Now suggest a strategy", history)

        call_kwargs = mock_client.chat.completions.create.call_args[1]
        messages = call_kwargs["messages"]
        user_contents = [m["content"] for m in messages if m["role"] == "user"]
        assert any("What is the trend?" in c for c in user_contents)
        assert result.response == "Follow-up answer."

    @patch("src.core.ai.executor.settings")
    @patch("src.core.ai.executor.openai.OpenAI")
    def test_reasoning_mode_uses_xai_base_url_and_model(self, mock_openai_cls, mock_settings):
        """Reasoning mode builds an OpenAI client with xAI base URL and AI_REASONING_MODEL."""
        mock_settings.XAI_API_KEY = "xai-test-key"
        mock_settings.XAI_API_BASE = "https://api.x.ai/v1"
        mock_settings.AI_REASONING_MODEL = "grok-3-mini"
        mock_settings.AI_REASONING_TEMPERATURE = 0.3
        mock_settings.AI_AGENT_TIMEOUT_SECONDS = 180
        mock_settings.AI_AGENT_REASONING_TIMEOUT_SECONDS = 300

        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client
        mock_client.chat.completions.create.return_value = _make_text_response("Reasoned answer.")

        result = execute_agent("AAPL", "1d", "Analyze", model_mode="reasoning")

        mock_openai_cls.assert_called_once_with(api_key="xai-test-key", base_url="https://api.x.ai/v1")
        create_kw = mock_client.chat.completions.create.call_args[1]
        assert create_kw["model"] == "grok-3-mini"
        assert create_kw["temperature"] == 0.3
        assert result.response == "Reasoned answer."

    @patch("src.core.ai.executor.settings")
    def test_reasoning_mode_missing_xai_key(self, mock_settings):
        mock_settings.XAI_API_KEY = ""
        mock_settings.AI_REASONING_MODEL = "grok-3-mini"

        with pytest.raises(ValueError, match=r"XAI_API_KEY|GROK_API_KEY"):
            execute_agent("AAPL", "1d", "Analyze", model_mode="reasoning")

    @patch("src.core.ai.executor.settings")
    def test_reasoning_mode_missing_model_id(self, mock_settings):
        mock_settings.XAI_API_KEY = "xai-key"
        mock_settings.AI_REASONING_MODEL = ""

        with pytest.raises(ValueError, match="AI_REASONING_MODEL"):
            execute_agent("AAPL", "1d", "Analyze", model_mode="reasoning")


# ---------------------------------------------------------------------------
# _resolve_agent_llm
# ---------------------------------------------------------------------------


class TestResolveAgentLlm:
    @patch("src.core.ai.executor.settings")
    @patch("src.core.ai.executor.openai.OpenAI")
    def test_standard_returns_openai_without_base_url(self, mock_openai_cls, mock_settings):
        mock_settings.OPENAI_API_KEY = "sk-test"
        mock_settings.AI_STANDARD_MODEL = "gpt-4o-mini"
        mock_settings.AI_TEMPERATURE = 0.3
        mock_settings.AI_AGENT_TIMEOUT_SECONDS = 180
        mock_settings.AI_AGENT_REASONING_TIMEOUT_SECONDS = 300

        _resolve_agent_llm("standard")

        mock_openai_cls.assert_called_once_with(api_key="sk-test")

    @patch("src.core.ai.executor.settings")
    @patch("src.core.ai.executor.openai.OpenAI")
    def test_reasoning_passes_base_url(self, mock_openai_cls, mock_settings):
        mock_settings.XAI_API_KEY = "xai"
        mock_settings.XAI_API_BASE = "https://api.x.ai/v1"
        mock_settings.AI_REASONING_MODEL = "grok-2"
        mock_settings.AI_REASONING_TEMPERATURE = 0.3
        mock_settings.AI_AGENT_TIMEOUT_SECONDS = 180
        mock_settings.AI_AGENT_REASONING_TIMEOUT_SECONDS = 300

        _client, model, temp = _resolve_agent_llm("reasoning")

        mock_openai_cls.assert_called_once_with(api_key="xai", base_url="https://api.x.ai/v1")
        assert model == "grok-2"
        assert temp == 0.3
