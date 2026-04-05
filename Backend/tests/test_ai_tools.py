"""
Tests for the AI agent tools module.
Mocks DataProvider and backtest_service so no external calls are made.
"""

from unittest.mock import patch

import pytest

from src.core.ai.tools import (
    TOOL_FUNCTIONS,
    TOOL_SCHEMAS,
    tool_compare_results,
    tool_find_best_strategy,
    tool_get_market_context,
    tool_list_strategies,
    tool_run_backtest,
    tool_run_multi_indicator_backtest,
    tool_run_quick_start_backtest,
)
from src.models.schemas import BacktestResult, Trade

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def mock_backtest_result() -> BacktestResult:
    """A realistic BacktestResult for mocking."""
    return BacktestResult(
        total_trades=10,
        win_rate=60.0,
        total_return=12.5,
        max_drawdown=5.2,
        sharpe_ratio=1.8,
        profit_factor=1.6,
        trades=[
            Trade(
                id="trade-1",
                entry_time=1700000000,
                exit_time=1700100000,
                entry_price=150.0,
                exit_price=153.0,
                type="LONG",
                size=100,
                pnl=300.0,
                pnl_percent=2.0,
                status="WIN",
            ),
            Trade(
                id="trade-2",
                entry_time=1700200000,
                exit_time=1700300000,
                entry_price=152.0,
                exit_price=150.5,
                type="LONG",
                size=100,
                pnl=-150.0,
                pnl_percent=-1.0,
                status="LOSS",
            ),
        ],
        equity_curve=[{"time": 1700000000, "value": 10300.0}],
    )


# ---------------------------------------------------------------------------
# tool_get_market_context
# ---------------------------------------------------------------------------


class TestToolGetMarketContext:
    def test_returns_context(self, ohlcv_df):
        with patch("src.core.ai.tools.shared_data_provider") as mock_dp:
            mock_dp.get_data_stale_first.return_value = ohlcv_df

            result = tool_get_market_context("AAPL", "1d")

        assert result["symbol"] == "AAPL"
        assert result["timeframe"] == "1d"
        assert result["bars_available"] == len(ohlcv_df)
        assert "MARKET CONTEXT: AAPL" in result["context"]

    def test_returns_error_for_missing_data(self):
        with patch("src.core.ai.tools.shared_data_provider") as mock_dp:
            mock_dp.get_data_stale_first.return_value = None

            result = tool_get_market_context("INVALID", "1d")

        assert "error" in result

    def test_returns_error_for_empty_df(self):
        import pandas as pd

        with patch("src.core.ai.tools.shared_data_provider") as mock_dp:
            mock_dp.get_data_stale_first.return_value = pd.DataFrame()

            result = tool_get_market_context("EMPTY", "1d")

        assert "error" in result


# ---------------------------------------------------------------------------
# tool_run_backtest
# ---------------------------------------------------------------------------


class TestToolRunBacktest:
    def test_returns_metrics(self, mock_backtest_result):
        with patch("src.core.ai.tools_backtest.run_legacy_backtest", return_value=mock_backtest_result):
            result = tool_run_backtest(
                symbol="AAPL",
                timeframe="1d",
                strategy="ma_cross",
                params={"fast_period": 10, "slow_period": 30},
            )

        assert result["total_trades"] == 10
        assert result["win_rate"] == 60.0
        assert result["total_return"] == 12.5
        assert result["sharpe_ratio"] == 1.8
        assert "trade_count_by_status" in result
        assert result["trade_count_by_status"]["WIN"] == 1
        assert result["trade_count_by_status"]["LOSS"] == 1

    def test_returns_error_on_failure(self):
        with patch("src.core.ai.tools_backtest.run_legacy_backtest", side_effect=ValueError("No data")):
            result = tool_run_backtest(symbol="BAD", timeframe="1d", strategy="rsi")

        assert "error" in result

    def test_default_params(self, mock_backtest_result):
        with patch("src.core.ai.tools_backtest.run_legacy_backtest", return_value=mock_backtest_result) as mock_fn:
            tool_run_backtest(symbol="AAPL", timeframe="1d", strategy="macd")

        call_args = mock_fn.call_args[0][0]
        assert call_args.initial_balance == 10000.0
        assert call_args.asset_class == "stock"


# ---------------------------------------------------------------------------
# tool_run_multi_indicator_backtest
# ---------------------------------------------------------------------------


class TestToolRunMultiIndicatorBacktest:
    def test_returns_metrics(self, mock_backtest_result):
        with patch("src.core.ai.tools_backtest.run_multi_indicator_backtest", return_value=mock_backtest_result):
            result = tool_run_multi_indicator_backtest(
                symbol="AAPL",
                timeframe="1d",
                asset_class="stock",
                initial_capital=10000.0,
                indicators=[
                    {
                        "id": "ma-1",
                        "type": "ma",
                        "label": "SMA 20/50",
                        "params": {"fast_period": 20, "slow_period": 50},
                    },
                ],
                entry_rules={
                    "long": {
                        "conditions": [{"id": "c1", "indicatorId": "ma-1", "condition": "ma_cross_up"}],
                        "logic": "AND",
                    },
                    "short": {"conditions": [], "logic": "AND"},
                },
                exit_rules={"tp": 2.0, "sl": 1.0},
                lookback_bars=500,
            )

        assert result["total_trades"] == 10
        assert result["win_rate"] == 60.0
        assert "error" not in result

    def test_returns_error_on_failure(self):
        with patch("src.core.ai.tools_backtest.run_multi_indicator_backtest", side_effect=ValueError("Bad config")):
            result = tool_run_multi_indicator_backtest(
                symbol="AAPL",
                timeframe="1d",
                asset_class="stock",
                initial_capital=10000.0,
                indicators=[],
                entry_rules={"long": {"conditions": [], "logic": "AND"}, "short": {"conditions": [], "logic": "AND"}},
                exit_rules={},
            )

        assert "error" in result

    def test_returns_generic_error_on_pydantic_validation(self):
        """Invalid params fail fast with a generic message (no raw validation dump to the LLM)."""
        result = tool_run_multi_indicator_backtest(
            symbol="AAPL",
            timeframe="1d",
            asset_class="stock",
            initial_capital=10000.0,
            indicators=[
                {"id": "bad", "type": "not_a_real_type", "label": "X", "params": {}},
            ],
            entry_rules={
                "long": {
                    "conditions": [{"id": "c1", "indicatorId": "bad", "condition": "ma_cross_up"}],
                    "logic": "AND",
                },
                "short": {"conditions": [], "logic": "AND"},
            },
            exit_rules={"tp": 2.0, "sl": 1.0},
        )

        assert result.get("error") == "Invalid multi-indicator backtest parameters."

    def test_signal_exit_long_passes_validation_and_calls_backtest(self, mock_backtest_result):
        with patch("src.core.ai.tools_backtest.run_multi_indicator_backtest", return_value=mock_backtest_result) as mock_fn:
            result = tool_run_multi_indicator_backtest(
                symbol="AAPL",
                timeframe="1d",
                asset_class="stock",
                initial_capital=10000.0,
                indicators=[
                    {"id": "ma-1", "type": "ma", "label": "SMA", "params": {"fast_period": 20, "slow_period": 50}},
                ],
                entry_rules={
                    "long": {
                        "conditions": [{"id": "c1", "indicatorId": "ma-1", "condition": "ma_cross_up"}],
                        "logic": "AND",
                    },
                    "short": {"conditions": [], "logic": "AND"},
                },
                exit_rules={
                    "tp": None,
                    "sl": None,
                    "opposite_signal": True,
                    "signal_exit_long": {
                        "conditions": [{"id": "x1", "indicatorId": "ma-1", "condition": "ma_cross_down"}],
                        "logic": "OR",
                    },
                },
            )

        assert "error" not in result
        call_data = mock_fn.call_args[0][0]
        assert call_data["exit_rules"]["signal_exit_long"]["conditions"][0]["condition"] == "ma_cross_down"

    def test_exit_rules_optional_with_defaults(self, mock_backtest_result):
        """exit_rules can be omitted and sensible defaults are applied."""
        with patch("src.core.ai.tools_backtest.run_multi_indicator_backtest", return_value=mock_backtest_result) as mock_fn:
            result = tool_run_multi_indicator_backtest(
                symbol="AAPL",
                timeframe="1d",
                asset_class="stock",
                initial_capital=10000.0,
                indicators=[
                    {"id": "ma-1", "type": "ma", "label": "SMA", "params": {"fast_period": 20, "slow_period": 50}}
                ],
                entry_rules={
                    "long": {
                        "conditions": [{"id": "c1", "indicatorId": "ma-1", "condition": "ma_cross_up"}],
                        "logic": "AND",
                    },
                    "short": {"conditions": [], "logic": "AND"},
                },
            )

        assert "error" not in result
        call_data = mock_fn.call_args[0][0]
        assert call_data["exit_rules"]["tp"] == 2.0
        assert call_data["exit_rules"]["sl"] == 1.0

    def test_exit_rules_extracted_from_entry_rules(self, mock_backtest_result):
        """exit_rules nested inside entry_rules by the LLM are extracted correctly."""
        with patch("src.core.ai.tools_backtest.run_multi_indicator_backtest", return_value=mock_backtest_result) as mock_fn:
            result = tool_run_multi_indicator_backtest(
                symbol="AAPL",
                timeframe="1d",
                asset_class="stock",
                initial_capital=10000.0,
                indicators=[
                    {"id": "ma-1", "type": "ma", "label": "SMA", "params": {"fast_period": 20, "slow_period": 50}}
                ],
                entry_rules={
                    "long": {"conditions": [], "logic": "AND"},
                    "short": {"conditions": [], "logic": "AND"},
                    "exit_rules": {
                        "tp": 3.0,
                        "sl": 1.5,
                        "opposite_signal": True,
                        "signal_exit": {
                            "conditions": [
                                {"id": "x1", "indicatorId": "ma-1", "condition": "ma_cross_down"},
                            ],
                            "logic": "OR",
                        },
                    },
                },
            )

        assert "error" not in result
        call_data = mock_fn.call_args[0][0]
        assert call_data["exit_rules"]["tp"] == 3.0
        assert call_data["exit_rules"]["sl"] == 1.5

    def test_indicator_params_default_when_missing(self, mock_backtest_result):
        """Indicators without params get sensible defaults filled in."""
        with patch("src.core.ai.tools_backtest.run_multi_indicator_backtest", return_value=mock_backtest_result) as mock_fn:
            result = tool_run_multi_indicator_backtest(
                symbol="AAPL",
                timeframe="1d",
                asset_class="stock",
                initial_capital=10000.0,
                indicators=[{"id": "rsi-1", "type": "rsi", "label": "RSI"}],
                entry_rules={
                    "long": {
                        "conditions": [{"id": "c1", "indicatorId": "rsi-1", "condition": "rsi_oversold"}],
                        "logic": "AND",
                    },
                    "short": {"conditions": [], "logic": "AND"},
                },
                exit_rules={"tp": 2.0, "sl": 1.0},
            )

        assert "error" not in result
        call_data = mock_fn.call_args[0][0]
        ind = call_data["indicators"][0]
        assert ind["params"]["rsi_period"] == 14
        assert ind["params"]["overbought"] == 70
        assert ind["params"]["oversold"] == 30


# ---------------------------------------------------------------------------
# _trades included in tool results
# ---------------------------------------------------------------------------


class TestTradesInToolResults:
    def test_run_backtest_includes_trades(self, mock_backtest_result):
        """tool_run_backtest returns _trades for frontend consumption."""
        with patch("src.core.ai.tools_backtest.run_legacy_backtest", return_value=mock_backtest_result):
            result = tool_run_backtest(symbol="AAPL", timeframe="1d", strategy="ma_cross")

        assert "_trades" in result
        assert len(result["_trades"]) == 2
        assert result["_trades"][0]["id"] == "trade-1"
        assert result["_trades"][0]["pnl"] == 300.0

    def test_multi_indicator_includes_trades(self, mock_backtest_result):
        """tool_run_multi_indicator_backtest returns _trades for frontend consumption."""
        with patch("src.core.ai.tools_backtest.run_multi_indicator_backtest", return_value=mock_backtest_result):
            result = tool_run_multi_indicator_backtest(
                symbol="AAPL",
                timeframe="1d",
                asset_class="stock",
                initial_capital=10000.0,
                indicators=[
                    {"id": "ma-1", "type": "ma", "label": "SMA", "params": {"fast_period": 20, "slow_period": 50}}
                ],
                entry_rules={
                    "long": {"conditions": [], "logic": "AND"},
                    "short": {"conditions": [], "logic": "AND"},
                },
                exit_rules={"tp": 2.0, "sl": 1.0},
            )

        assert "_trades" in result
        assert len(result["_trades"]) == 2


# ---------------------------------------------------------------------------
# tool_list_strategies
# ---------------------------------------------------------------------------


class TestToolListStrategies:
    def test_returns_all_strategies(self):
        result = tool_list_strategies()

        assert "legacy_strategies" in result
        assert "multi_indicator" in result

        names = [s["name"] for s in result["legacy_strategies"]]
        assert "ma_cross" in names
        assert "breakout" in names
        assert "rsi" in names
        assert "macd" in names

    def test_each_strategy_has_parameters(self):
        result = tool_list_strategies()

        for strategy in result["legacy_strategies"]:
            assert "parameters" in strategy
            assert len(strategy["parameters"]) > 0

    def test_multi_indicator_has_conditions(self):
        result = tool_list_strategies()

        mi = result["multi_indicator"]
        assert "available_conditions" in mi
        assert "ma" in mi["available_conditions"]
        assert "rsi" in mi["available_conditions"]


# ---------------------------------------------------------------------------
# tool_compare_results
# ---------------------------------------------------------------------------


class TestToolCompareResults:
    def test_comparison_output(self):
        result_a = {
            "total_trades": 20,
            "win_rate": 55.0,
            "total_return": 8.0,
            "max_drawdown": 10.0,
            "sharpe_ratio": 1.2,
            "profit_factor": 1.3,
        }
        result_b = {
            "total_trades": 15,
            "win_rate": 65.0,
            "total_return": 12.0,
            "max_drawdown": 7.0,
            "sharpe_ratio": 1.8,
            "profit_factor": 1.9,
        }

        result = tool_compare_results(result_a, result_b, "MA Cross", "RSI")

        assert result["label_a"] == "MA Cross"
        assert result["label_b"] == "RSI"
        assert result["metrics"]["win_rate"]["better"] == "RSI"
        assert result["metrics"]["total_return"]["better"] == "RSI"
        assert result["metrics"]["max_drawdown"]["better"] == "RSI"

    def test_tie_detection(self):
        result_a = {
            "win_rate": 50.0,
            "total_return": 0.0,
            "max_drawdown": 5.0,
            "sharpe_ratio": 0.0,
            "profit_factor": 1.0,
            "total_trades": 10,
        }
        result_b = {
            "win_rate": 50.0,
            "total_return": 0.0,
            "max_drawdown": 5.0,
            "sharpe_ratio": 0.0,
            "profit_factor": 1.0,
            "total_trades": 10,
        }

        result = tool_compare_results(result_a, result_b)

        for m in result["metrics"].values():
            assert m["better"] == "tie"


# ---------------------------------------------------------------------------
# Registry and schemas
# ---------------------------------------------------------------------------


class TestToolRegistry:
    def test_all_schemas_have_matching_functions(self):
        schema_names = {s["function"]["name"] for s in TOOL_SCHEMAS}
        function_names = set(TOOL_FUNCTIONS.keys())
        assert schema_names == function_names

    def test_all_functions_are_callable(self):
        for name, func in TOOL_FUNCTIONS.items():
            assert callable(func), f"{name} is not callable"

    def test_schemas_are_valid_openai_format(self):
        for schema in TOOL_SCHEMAS:
            assert schema["type"] == "function"
            assert "function" in schema
            func = schema["function"]
            assert "name" in func
            assert "description" in func
            assert "parameters" in func


# ---------------------------------------------------------------------------
# tool_run_quick_start_backtest
# ---------------------------------------------------------------------------


class TestToolRunQuickStartBacktest:
    def test_returns_metrics_for_ma(self, mock_backtest_result):
        with patch("src.core.ai.tools_backtest.run_multi_indicator_backtest", return_value=mock_backtest_result):
            result = tool_run_quick_start_backtest(symbol="AAPL", timeframe="1d", indicator_type="ma")

        assert result["total_trades"] == 10
        assert result["sharpe_ratio"] == 1.8
        assert result["indicator_type"] == "ma"
        assert result["rule_style"] == "regime"
        assert "params_used" in result

    def test_returns_metrics_for_rsi(self, mock_backtest_result):
        with patch("src.core.ai.tools_backtest.run_multi_indicator_backtest", return_value=mock_backtest_result):
            result = tool_run_quick_start_backtest(symbol="AAPL", timeframe="1d", indicator_type="rsi")

        assert result["indicator_type"] == "rsi"
        assert result["rule_style"] == "threshold"

    def test_invalid_indicator_type(self):
        result = tool_run_quick_start_backtest(symbol="AAPL", timeframe="1d", indicator_type="invalid")
        assert "error" in result
        assert "Unsupported" in result["error"]

    def test_custom_params_override_defaults(self, mock_backtest_result):
        with patch("src.core.ai.tools_backtest.run_multi_indicator_backtest", return_value=mock_backtest_result):
            result = tool_run_quick_start_backtest(
                symbol="AAPL", timeframe="1d", indicator_type="ma", params={"fast_period": 10}
            )

        assert result["params_used"]["fast_period"] == 10
        # slow_period should still have the default
        assert result["params_used"]["slow_period"] == 50

    def test_default_params_when_none_provided(self, mock_backtest_result):
        with patch("src.core.ai.tools_backtest.run_multi_indicator_backtest", return_value=mock_backtest_result):
            result = tool_run_quick_start_backtest(symbol="AAPL", timeframe="1d", indicator_type="macd")

        assert result["params_used"]["fast_ema"] == 12
        assert result["params_used"]["slow_ema"] == 26

    def test_includes_trades(self, mock_backtest_result):
        with patch("src.core.ai.tools_backtest.run_multi_indicator_backtest", return_value=mock_backtest_result):
            result = tool_run_quick_start_backtest(symbol="AAPL", timeframe="1d", indicator_type="ma")

        assert "_trades" in result
        assert len(result["_trades"]) == 2

    def test_invalid_symbol(self):
        result = tool_run_quick_start_backtest(symbol="", timeframe="1d", indicator_type="ma")
        assert "error" in result

    def test_invalid_timeframe(self):
        result = tool_run_quick_start_backtest(symbol="AAPL", timeframe="99x", indicator_type="ma")
        assert "error" in result

    def test_all_indicator_types_supported(self, mock_backtest_result):
        """Every type in _STRATEGY_TEMPLATES should work without error."""
        all_types = ["ma", "ema", "macd", "rsi", "williams", "boll", "donchian", "sr", "atr", "obv"]
        with patch("src.core.ai.tools_backtest.run_multi_indicator_backtest", return_value=mock_backtest_result):
            for ind_type in all_types:
                result = tool_run_quick_start_backtest(symbol="AAPL", timeframe="1d", indicator_type=ind_type)
                assert "error" not in result, f"{ind_type} returned error: {result.get('error')}"
                assert result["indicator_type"] == ind_type


# ---------------------------------------------------------------------------
# tool_find_best_strategy
# ---------------------------------------------------------------------------


class TestToolFindBestStrategy:
    def test_returns_top_5(self, mock_backtest_result):
        with patch("src.core.ai.tools_backtest.run_multi_indicator_backtest", return_value=mock_backtest_result):
            result = tool_find_best_strategy(symbol="AAPL", timeframe="1d")

        assert "error" not in result
        assert "top_5" in result
        assert len(result["top_5"]) <= 5
        assert result["top_5"][0]["rank"] == 1
        assert result["total_strategies_tested"] > 0
        assert result["successful_tests"] > 0

    def test_top_level_metrics_from_best(self, mock_backtest_result):
        """Top-level metrics should match the #1 ranked result for executor detection."""
        with patch("src.core.ai.tools_backtest.run_multi_indicator_backtest", return_value=mock_backtest_result):
            result = tool_find_best_strategy(symbol="AAPL", timeframe="1d")

        assert result["total_trades"] == result["top_5"][0]["total_trades"]
        assert result["sharpe_ratio"] == result["top_5"][0]["sharpe_ratio"]

    def test_includes_trades_from_best(self, mock_backtest_result):
        with patch("src.core.ai.tools_backtest.run_multi_indicator_backtest", return_value=mock_backtest_result):
            result = tool_find_best_strategy(symbol="AAPL", timeframe="1d")

        assert "_trades" in result
        assert len(result["_trades"]) == 2

    def test_filter_by_indicator_types(self, mock_backtest_result):
        with patch("src.core.ai.tools_backtest.run_multi_indicator_backtest", return_value=mock_backtest_result):
            result = tool_find_best_strategy(
                symbol="AAPL", timeframe="1d", indicator_types=["ma", "rsi"]
            )

        assert "error" not in result
        # All results should be ma or rsi
        for r in result["top_5"]:
            assert r["indicator_type"] in ("ma", "rsi")

    def test_invalid_indicator_types_rejected(self):
        result = tool_find_best_strategy(symbol="AAPL", timeframe="1d", indicator_types=["bogus"])
        assert "error" in result

    def test_optimize_for_total_return(self, mock_backtest_result):
        with patch("src.core.ai.tools_backtest.run_multi_indicator_backtest", return_value=mock_backtest_result):
            result = tool_find_best_strategy(
                symbol="AAPL", timeframe="1d", optimize_for="total_return"
            )

        assert result["optimize_for"] == "total_return"
        assert "error" not in result

    def test_invalid_optimize_for(self):
        result = tool_find_best_strategy(symbol="AAPL", timeframe="1d", optimize_for="bad_metric")
        assert "error" in result

    def test_invalid_symbol(self):
        result = tool_find_best_strategy(symbol="", timeframe="1d")
        assert "error" in result

    def test_all_failures_returns_error(self):
        """When every backtest fails, return an error with details."""
        with patch(
            "src.core.ai.tools_backtest.run_multi_indicator_backtest",
            side_effect=ValueError("No data"),
        ):
            result = tool_find_best_strategy(symbol="AAPL", timeframe="1d")

        assert "error" in result
        assert "failed" in result["error"].lower()
