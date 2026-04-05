"""
Integration tests for the AI agent system.

Simulates realistic multi-step agent conversations with mocked LLM responses.
Tests the full flow: router → analyst → executor → tools → backtest_service.
The LLM is mocked but tools execute against real (fixture) data.
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from src.core.ai.executor import execute_agent
from src.core.ai.tools import (
    _validate_symbol,
    _validate_timeframe,
    tool_get_market_context,
    tool_list_strategies,
    tool_run_backtest,
)
from src.models.ai_schemas import AgentRequest

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _text_response(content: str) -> MagicMock:
    msg = SimpleNamespace(content=content, tool_calls=None)
    resp = MagicMock()
    resp.choices = [SimpleNamespace(message=msg)]
    return resp


def _tool_call_response(calls: list[tuple[str, str, dict]], content: str = "") -> MagicMock:
    tc_objects = [
        SimpleNamespace(
            id=call_id,
            function=SimpleNamespace(name=name, arguments=json.dumps(args)),
        )
        for call_id, name, args in calls
    ]
    msg = SimpleNamespace(content=content, tool_calls=tc_objects)
    resp = MagicMock()
    resp.choices = [SimpleNamespace(message=msg)]
    return resp


# ---------------------------------------------------------------------------
# Full agent loop: analyze → backtest → respond
# ---------------------------------------------------------------------------


class TestAgentAnalyzeAndBacktest:
    """Simulate a 3-iteration agent that fetches context, runs a backtest, then responds."""

    @patch("src.core.ai.executor.settings")
    @patch("src.core.ai.executor.openai.OpenAI")
    @patch("src.core.ai.tools.shared_data_provider")
    @patch("src.core.ai.tools_backtest.run_legacy_backtest")
    def test_full_analyze_backtest_flow(self, mock_legacy_bt, mock_dp, mock_openai_cls, mock_settings, ohlcv_df):
        mock_settings.OPENAI_API_KEY = "test-key"
        mock_settings.AI_STANDARD_MODEL = "gpt-4o-mini"
        mock_settings.AI_TEMPERATURE = 0.3
        mock_settings.AI_AGENT_TIMEOUT_SECONDS = 180
        mock_settings.AI_AGENT_REASONING_TIMEOUT_SECONDS = 300

        mock_dp.get_data_stale_first.return_value = ohlcv_df

        from src.models.schemas import BacktestResult, Trade

        mock_legacy_bt.return_value = BacktestResult(
            total_trades=8,
            win_rate=62.5,
            total_return=7.3,
            max_drawdown=4.1,
            sharpe_ratio=1.5,
            profit_factor=1.7,
            trades=[
                Trade(
                    id="t1",
                    entry_time=1700000000,
                    exit_time=1700100000,
                    entry_price=100.0,
                    exit_price=102.0,
                    type="LONG",
                    size=100,
                    pnl=200.0,
                    pnl_percent=2.0,
                    status="WIN",
                ),
            ],
            equity_curve=[{"time": 1700000000, "value": 10200.0}],
        )

        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client

        step1 = _tool_call_response([("tc-1", "get_market_context", {"symbol": "AAPL", "timeframe": "1d"})])
        step2 = _tool_call_response(
            [
                (
                    "tc-2",
                    "run_backtest",
                    {
                        "symbol": "AAPL",
                        "timeframe": "1d",
                        "strategy": "ma_cross",
                        "params": {"fast_period": 20, "slow_period": 50, "tp": 2.0, "sl": 1.0},
                    },
                )
            ]
        )
        step3 = _text_response(
            "## Analysis\n\nBased on the market data and backtest results:\n\n"
            "- **Strategy**: MA Cross (20/50)\n"
            "- **Win Rate**: 62.5%\n"
            "- **Total Return**: 7.3%\n"
            "- **Sharpe Ratio**: 1.5\n\n"
            "The bullish trend supports a trend-following approach."
        )

        mock_client.chat.completions.create.side_effect = [step1, step2, step3]

        result = execute_agent("AAPL", "1d", "Analyze AAPL and suggest a strategy with backtest")

        assert result.iterations == 3
        assert len(result.tool_calls_made) == 2
        assert result.tool_calls_made[0].tool_name == "get_market_context"
        assert result.tool_calls_made[0].success is True
        assert result.tool_calls_made[1].tool_name == "run_backtest"
        assert result.tool_calls_made[1].success is True

        assert len(result.backtest_results) == 1
        assert result.backtest_results[0].win_rate == 62.5
        assert result.backtest_results[0].total_return == 7.3
        assert result.backtest_results[0].strategy_description != ""

        assert "62.5" in result.response
        assert result.symbol == "AAPL"


# ---------------------------------------------------------------------------
# Agent with failed tool call recovers gracefully
# ---------------------------------------------------------------------------


class TestAgentToolFailureRecovery:
    """Simulate an agent where the first tool fails but it recovers."""

    @patch("src.core.ai.executor.settings")
    @patch("src.core.ai.executor.openai.OpenAI")
    @patch("src.core.ai.tools.shared_data_provider")
    def test_recovers_from_missing_data(self, mock_dp, mock_openai_cls, mock_settings, ohlcv_df):
        mock_settings.OPENAI_API_KEY = "test-key"
        mock_settings.AI_STANDARD_MODEL = "gpt-4o-mini"
        mock_settings.AI_TEMPERATURE = 0.3
        mock_settings.AI_AGENT_TIMEOUT_SECONDS = 180
        mock_settings.AI_AGENT_REASONING_TIMEOUT_SECONDS = 300

        mock_dp.get_data_stale_first.side_effect = [None, ohlcv_df]

        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client

        step1 = _tool_call_response([("tc-1", "get_market_context", {"symbol": "INVALID", "timeframe": "1d"})])
        step2 = _tool_call_response([("tc-2", "get_market_context", {"symbol": "AAPL", "timeframe": "1d"})])
        step3 = _text_response("AAPL analysis complete after retrying with correct symbol.")

        mock_client.chat.completions.create.side_effect = [step1, step2, step3]

        result = execute_agent("AAPL", "1d", "Analyze this chart")

        assert result.iterations == 3
        assert len(result.tool_calls_made) == 2
        assert result.tool_calls_made[0].success is False
        assert result.tool_calls_made[1].success is True
        assert "AAPL" in result.response


# ---------------------------------------------------------------------------
# Agent with multiple backtests (comparison flow)
# ---------------------------------------------------------------------------


class TestAgentMultipleBacktests:
    """Simulate an agent running two backtests and comparing them."""

    @patch("src.core.ai.executor.settings")
    @patch("src.core.ai.executor.openai.OpenAI")
    @patch("src.core.ai.tools_backtest.run_legacy_backtest")
    def test_two_backtests_captured(self, mock_legacy_bt, mock_openai_cls, mock_settings):
        mock_settings.OPENAI_API_KEY = "test-key"
        mock_settings.AI_STANDARD_MODEL = "gpt-4o-mini"
        mock_settings.AI_TEMPERATURE = 0.3
        mock_settings.AI_AGENT_TIMEOUT_SECONDS = 180
        mock_settings.AI_AGENT_REASONING_TIMEOUT_SECONDS = 300

        from src.models.schemas import BacktestResult

        results_sequence = [
            BacktestResult(
                total_trades=10,
                win_rate=55.0,
                total_return=5.0,
                max_drawdown=8.0,
                sharpe_ratio=0.9,
                profit_factor=1.2,
                trades=[],
                equity_curve=[],
            ),
            BacktestResult(
                total_trades=12,
                win_rate=66.0,
                total_return=14.0,
                max_drawdown=5.0,
                sharpe_ratio=2.1,
                profit_factor=2.0,
                trades=[],
                equity_curve=[],
            ),
        ]
        mock_legacy_bt.side_effect = results_sequence

        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client

        step1 = _tool_call_response(
            [
                ("tc-1", "run_backtest", {"symbol": "AAPL", "timeframe": "1d", "strategy": "ma_cross"}),
                ("tc-2", "run_backtest", {"symbol": "AAPL", "timeframe": "1d", "strategy": "rsi"}),
            ]
        )
        step2 = _text_response("RSI outperformed MA Cross with 14% return vs 5%.")

        mock_client.chat.completions.create.side_effect = [step1, step2]

        result = execute_agent("AAPL", "1d", "Compare MA Cross vs RSI")

        assert result.iterations == 2
        assert len(result.tool_calls_made) == 2
        assert len(result.backtest_results) == 2
        assert result.backtest_results[0].total_return == 5.0
        assert result.backtest_results[1].total_return == 14.0


# ---------------------------------------------------------------------------
# Input validation (tools hardening)
# ---------------------------------------------------------------------------


class TestInputValidation:
    def test_validate_symbol_normalizes_case(self):
        assert _validate_symbol("aapl") == "AAPL"
        assert _validate_symbol("  msft  ") == "MSFT"

    def test_validate_symbol_rejects_empty(self):
        with pytest.raises(ValueError, match="Invalid symbol"):
            _validate_symbol("")

    def test_validate_symbol_rejects_too_long(self):
        with pytest.raises(ValueError, match="Invalid symbol"):
            _validate_symbol("A" * 21)

    def test_validate_timeframe_valid(self):
        assert _validate_timeframe("1d") == "1d"
        assert _validate_timeframe("1H") == "1h"
        assert _validate_timeframe("5m") == "5m"
        assert _validate_timeframe("30m") == "30m"

    def test_validate_timeframe_invalid(self):
        with pytest.raises(ValueError, match="Invalid timeframe"):
            _validate_timeframe("2h")

    def test_run_backtest_invalid_strategy(self):
        result = tool_run_backtest(symbol="AAPL", timeframe="1d", strategy="invalid_strat")
        assert "error" in result
        assert "Invalid strategy" in result["error"]

    def test_run_backtest_invalid_timeframe(self):
        result = tool_run_backtest(symbol="AAPL", timeframe="2h", strategy="rsi")
        assert "error" in result
        assert "Invalid timeframe" in result["error"]

    def test_run_backtest_clamps_balance(self):
        with patch("src.core.ai.tools_backtest.run_legacy_backtest") as mock_bt:
            from src.models.schemas import BacktestResult

            mock_bt.return_value = BacktestResult(
                total_trades=0,
                win_rate=0,
                total_return=0,
                max_drawdown=0,
                sharpe_ratio=0,
                profit_factor=0,
                trades=[],
                equity_curve=[],
            )
            tool_run_backtest(symbol="AAPL", timeframe="1d", strategy="rsi", initial_balance=50.0)

            call_args = mock_bt.call_args[0][0]
            assert call_args.initial_balance >= 100.0

    def test_get_market_context_invalid_symbol(self):
        result = tool_get_market_context(symbol="", timeframe="1d")
        assert "error" in result

    def test_list_strategies_no_args(self):
        result = tool_list_strategies()
        assert "legacy_strategies" in result


# ---------------------------------------------------------------------------
# AgentRequest model validation
# ---------------------------------------------------------------------------


class TestAgentRequestValidation:
    def test_valid_request(self):
        req = AgentRequest(symbol="AAPL", timeframe="1d", goal="Analyze the chart")
        assert req.symbol == "AAPL"
        assert req.goal == "Analyze the chart"

    def test_goal_too_short(self):
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            AgentRequest(symbol="AAPL", timeframe="1d", goal="Hi")

    def test_default_timeframe(self):
        req = AgentRequest(symbol="AAPL", goal="Analyze")
        assert req.timeframe == "1d"

    def test_empty_conversation_history(self):
        req = AgentRequest(symbol="AAPL", goal="Analyze the trend")
        assert req.conversation_history == []
