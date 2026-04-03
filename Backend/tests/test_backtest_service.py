"""
Tests for src/core/backtest_service.py
Covers _flip_rule_conditions, run_legacy_backtest, and run_multi_indicator_backtest.
Uses mocked DataProvider so no external calls are made.
"""

from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException

from src.core.backtest_service import (
    _flip_rule_conditions,
    _rule_has_conditions,
    run_legacy_backtest,
    run_multi_indicator_backtest,
)
from src.models.schemas import BacktestRequest, BacktestResult

# ───────────────────── Helpers ─────────────────────


def _make_ohlcv(n: int = 150, trend: float = 0.3) -> pd.DataFrame:
    """Build an n-bar OHLCV DataFrame with a slight uptrend for deterministic backtests."""
    np.random.seed(42)
    close = 100.0 + np.cumsum(np.random.randn(n) * 0.5 + trend)
    high = close + np.abs(np.random.randn(n) * 0.5) + 0.2
    low = close - np.abs(np.random.randn(n) * 0.5) - 0.2
    open_ = close + np.random.randn(n) * 0.15
    volume = np.random.randint(1000, 10000, n).astype(float)
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=pd.date_range("2024-01-01", periods=n, freq="D"),
    )


def _make_signals(df: pd.DataFrame) -> list[dict]:
    """Create two deterministic signals referencing the df index."""
    return [
        {"time": df.index[10], "type": "LONG", "price": float(df.iloc[10]["close"])},
        {"time": df.index[40], "type": "SHORT", "price": float(df.iloc[40]["close"])},
    ]


# ───────────────────── _flip_rule_conditions ─────────────────────


class TestFlipRuleConditions:
    def test_flip_known_conditions(self):
        rule = {
            "conditions": [
                {"id": "c1", "condition": "macd_cross_up"},
                {"id": "c2", "condition": "rsi_oversold"},
            ],
            "logic": "AND",
        }
        result = _flip_rule_conditions(rule)
        assert result is not None
        conds = {c["condition"] for c in result["conditions"]}
        assert "macd_cross_down" in conds
        assert "rsi_overbought" in conds
        assert result["logic"] == "AND"

    def test_flip_preserves_other_fields(self):
        rule = {
            "conditions": [{"id": "c1", "indicatorId": "ind1", "condition": "ema_cross_up"}],
            "logic": "OR",
        }
        result = _flip_rule_conditions(rule)
        assert result["conditions"][0]["id"] == "c1"
        assert result["conditions"][0]["indicatorId"] == "ind1"

    def test_none_rule(self):
        assert _flip_rule_conditions(None) is None

    def test_empty_rule(self):
        assert _flip_rule_conditions({}) is None

    def test_no_conditions_key(self):
        assert _flip_rule_conditions({"logic": "OR"}) is None

    def test_empty_conditions_list(self):
        assert _flip_rule_conditions({"conditions": [], "logic": "OR"}) is None

    def test_unknown_conditions_returns_none(self):
        rule = {"conditions": [{"id": "c1", "condition": "unknown_cond"}], "logic": "OR"}
        assert _flip_rule_conditions(rule) is None

    def test_all_known_opposites(self):
        pairs = [
            ("ma_cross_up", "ma_cross_down"),
            ("ma_fast_above_slow", "ma_fast_below_slow"),
            ("ema_cross_up", "ema_cross_down"),
            ("ema_fast_above_slow", "ema_fast_below_slow"),
            ("atr_rising", "atr_falling"),
            ("rsi_oversold", "rsi_overbought"),
            ("macd_cross_up", "macd_cross_down"),
            ("macd_above_signal", "macd_below_signal"),
            ("boll_touch_lower", "boll_touch_upper"),
            ("donchian_breakout_up", "donchian_breakout_down"),
            ("donchian_touch_upper", "donchian_touch_lower"),
            ("williams_oversold", "williams_overbought"),
            ("obv_rising", "obv_falling"),
        ]
        for cond, expected in pairs:
            rule = {"conditions": [{"id": "c1", "condition": cond}], "logic": "OR"}
            result = _flip_rule_conditions(rule)
            assert result["conditions"][0]["condition"] == expected

    def test_default_logic_is_or(self):
        rule = {"conditions": [{"id": "c1", "condition": "rsi_oversold"}]}
        result = _flip_rule_conditions(rule)
        assert result["logic"] == "OR"


class TestRuleHasConditions:
    def test_nonempty(self):
        assert _rule_has_conditions({"conditions": [{"id": "c1", "condition": "x"}], "logic": "OR"})

    def test_empty_list(self):
        assert not _rule_has_conditions({"conditions": [], "logic": "OR"})

    def test_none(self):
        assert not _rule_has_conditions(None)


# ───────────────────── run_legacy_backtest ─────────────────────


class TestRunLegacyBacktest:
    @pytest.fixture
    def df(self):
        return _make_ohlcv(150)

    def test_breakout_returns_backtest_result(self, df):
        request = BacktestRequest(symbol="AAPL", timeframe="1d", strategy="breakout")
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            result = run_legacy_backtest(request)

        assert isinstance(result, BacktestResult)
        assert result.total_trades >= 0
        assert isinstance(result.trades, list)
        assert isinstance(result.equity_curve, list)

    def test_no_data_raises_404(self):
        request = BacktestRequest(symbol="INVALID", timeframe="1d")
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = pd.DataFrame()
            with pytest.raises(HTTPException) as exc_info:
                run_legacy_backtest(request)
            assert exc_info.value.status_code == 404

    def test_ma_cross_strategy(self, df):
        request = BacktestRequest(
            symbol="AAPL",
            timeframe="1d",
            strategy="ma_cross",
            params={"fast_period": 10, "slow_period": 30},
        )
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            result = run_legacy_backtest(request)

        assert isinstance(result, BacktestResult)

    def test_rsi_strategy(self, df):
        request = BacktestRequest(
            symbol="AAPL",
            timeframe="1d",
            strategy="rsi",
            params={"p1": 14, "p2": 70, "p3": 30, "sl": [1.0], "tp": [2.0], "takeProfit": 2.0, "stopLoss": 1.0},
        )
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            result = run_legacy_backtest(request)

        assert isinstance(result, BacktestResult)

    def test_macd_strategy(self, df):
        request = BacktestRequest(
            symbol="AAPL",
            timeframe="1d",
            strategy="macd",
            params={"p1": 12, "p2": 26, "p3": 9, "sl": [1.0], "tp": [2.0], "takeProfit": 2.0, "stopLoss": 1.0},
        )
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            result = run_legacy_backtest(request)

        assert isinstance(result, BacktestResult)

    def test_unknown_strategy_defaults_to_breakout(self, df):
        request = BacktestRequest(symbol="AAPL", timeframe="1d", strategy="nonexistent")
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            result = run_legacy_backtest(request)

        assert isinstance(result, BacktestResult)

    def test_forex_symbol_prefixed(self, df):
        request = BacktestRequest(symbol="EURUSD", timeframe="1h", asset_class="forex")
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            run_legacy_backtest(request)

        mock_dp.fetch_data.assert_called_once_with("C:EURUSD", "1h")

    def test_history_bars_limits_data(self, df):
        request = BacktestRequest(
            symbol="AAPL",
            timeframe="1d",
            strategy="breakout",
            params={"history_bars": 50},
        )
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            result = run_legacy_backtest(request)

        assert isinstance(result, BacktestResult)

    def test_with_signals_produces_trades(self, df):
        request = BacktestRequest(
            symbol="AAPL",
            timeframe="1d",
            strategy="breakout",
            initial_balance=10000.0,
            asset_class="stock",
        )
        signals = _make_signals(df)

        with (
            patch("src.core.backtest_service.shared_data_provider") as mock_dp,
            patch("src.core.backtest_service.generate_breakout_signals", return_value=signals),
        ):
            mock_dp.fetch_data.return_value = df
            result = run_legacy_backtest(request)

        assert result.total_trades == 2
        assert all(t.pnl != 0 or t.status == "BREAKEVEN" for t in result.trades)

    def test_ma_cross_exit_conditions(self, df):
        request = BacktestRequest(
            symbol="AAPL",
            timeframe="1d",
            strategy="ma_cross",
            params={
                "fast_period": 10,
                "slow_period": 30,
                "exit_tp_sl": False,
                "exit_opposite_cross": False,
                "exit_time_limit": False,
            },
        )
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            result = run_legacy_backtest(request)

        assert isinstance(result, BacktestResult)

    def test_sensitivity_param_forwarded(self, df):
        request = BacktestRequest(
            symbol="AAPL",
            timeframe="1d",
            strategy="breakout",
            sensitivity=0.5,
        )
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            result = run_legacy_backtest(request)

        assert isinstance(result, BacktestResult)

    def test_short_signal_tp_sl(self, df):
        signals = [{"time": df.index[10], "type": "SHORT", "price": float(df.iloc[10]["close"])}]
        request = BacktestRequest(
            symbol="AAPL",
            timeframe="1d",
            strategy="breakout",
            asset_class="stock",
            params={"takeProfit": 5, "stopLoss": 3},
        )
        with (
            patch("src.core.backtest_service.shared_data_provider") as mock_dp,
            patch("src.core.backtest_service.generate_breakout_signals", return_value=signals),
        ):
            mock_dp.fetch_data.return_value = df
            result = run_legacy_backtest(request)

        assert result.total_trades == 1


# ───────────────────── run_multi_indicator_backtest ─────────────────────


class TestRunMultiIndicatorBacktest:
    @pytest.fixture
    def df(self):
        return _make_ohlcv(150)

    @pytest.fixture
    def base_request(self):
        return {
            "symbol": "AAPL",
            "timeframe": "1d",
            "asset_class": "stock",
            "initial_capital": 10000.0,
            "indicators": [{"id": "sma1", "type": "ma", "label": "SMA 20", "params": {"period": 20, "type": "sma"}}],
            "entry_rules": {
                "long": {
                    "conditions": [{"id": "c1", "indicatorId": "sma1", "condition": "ma_cross_up"}],
                    "logic": "OR",
                },
                "short": {
                    "conditions": [{"id": "c2", "indicatorId": "sma1", "condition": "ma_cross_down"}],
                    "logic": "OR",
                },
            },
            "exit_rules": {"tp": 2.0, "sl": 1.0},
            "lookback_bars": 100,
        }

    def test_basic_returns_result(self, df, base_request):
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            mock_dp.fetch_historical_data.return_value = None
            result = run_multi_indicator_backtest(base_request)

        assert isinstance(result, BacktestResult)
        assert result.total_trades >= 0

    def test_no_data_raises_404(self, base_request):
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = pd.DataFrame()
            with pytest.raises(HTTPException) as exc_info:
                run_multi_indicator_backtest(base_request)
            assert exc_info.value.status_code == 404

    def test_negative_capital_raises_400(self, base_request):
        base_request["initial_capital"] = -1000.0
        with pytest.raises(HTTPException) as exc_info:
            run_multi_indicator_backtest(base_request)
        assert exc_info.value.status_code == 400

    def test_negative_lookback_raises_400(self, df, base_request):
        base_request["lookback_bars"] = -5
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            with pytest.raises(HTTPException) as exc_info:
                run_multi_indicator_backtest(base_request)
            assert exc_info.value.status_code == 400

    def test_lookback_clamp_small(self, df, base_request):
        base_request["lookback_bars"] = 10
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            mock_dp.fetch_historical_data.return_value = None
            result = run_multi_indicator_backtest(base_request)

        assert isinstance(result, BacktestResult)

    def test_lookback_clamp_large(self, df, base_request):
        base_request["lookback_bars"] = 99999
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            mock_dp.fetch_historical_data.return_value = None
            result = run_multi_indicator_backtest(base_request)

        assert isinstance(result, BacktestResult)

    def test_lookback_none_uses_default(self, df, base_request):
        base_request["lookback_bars"] = None
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            mock_dp.fetch_historical_data.return_value = None
            result = run_multi_indicator_backtest(base_request)

        assert isinstance(result, BacktestResult)

    def test_forex_symbol_prefixed(self, df, base_request):
        base_request["symbol"] = "EURUSD"
        base_request["asset_class"] = "forex"
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            mock_dp.fetch_historical_data.return_value = None
            run_multi_indicator_backtest(base_request)

        mock_dp.fetch_data.assert_called_once_with("C:EURUSD", "1d")

    def test_no_tp_sl(self, df, base_request):
        base_request["exit_rules"] = {"tp": None, "sl": None}
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            mock_dp.fetch_historical_data.return_value = None
            result = run_multi_indicator_backtest(base_request)

        assert isinstance(result, BacktestResult)

    def test_opposite_signal_exit(self, df, base_request):
        """opposite_signal requires explicit signal_exit (or per-side) rules."""
        base_request["exit_rules"] = {
            "tp": 2.0,
            "sl": 1.0,
            "opposite_signal": True,
            "signal_exit": {
                "conditions": [{"id": "c1", "indicatorId": "sma1", "condition": "ma_cross_down"}],
                "logic": "OR",
            },
        }
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            mock_dp.fetch_historical_data.return_value = None
            result = run_multi_indicator_backtest(base_request)

        assert isinstance(result, BacktestResult)

    def test_opposite_signal_without_signal_rules_raises_400(self, df, base_request):
        base_request["exit_rules"] = {"tp": 2.0, "sl": 1.0, "opposite_signal": True}
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            with pytest.raises(HTTPException) as exc_info:
                run_multi_indicator_backtest(base_request)
            assert exc_info.value.status_code == 400

    def test_opposite_signal_with_signal_exit_runs(self, df, base_request):
        """Explicit signal_exit applies to both sides when no per-side overrides."""
        base_request["exit_rules"] = {
            "tp": None,
            "sl": None,
            "opposite_signal": True,
            "signal_exit": {
                "conditions": [{"id": "c1", "indicatorId": "sma1", "condition": "ma_cross_down"}],
                "logic": "OR",
            },
        }
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            mock_dp.fetch_historical_data.return_value = None
            result = run_multi_indicator_backtest(base_request)

        assert isinstance(result, BacktestResult)

    def test_opposite_signal_with_signal_exit_long_only_runs(self, df, base_request):
        """Per-side signal_exit_long satisfies opposite_signal without signal_exit_short."""
        base_request["exit_rules"] = {
            "tp": None,
            "sl": None,
            "opposite_signal": True,
            "signal_exit_long": {
                "conditions": [{"id": "c1", "indicatorId": "sma1", "condition": "ma_cross_down"}],
                "logic": "OR",
            },
        }
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            mock_dp.fetch_historical_data.return_value = None
            result = run_multi_indicator_backtest(base_request)

        assert isinstance(result, BacktestResult)

    def test_max_holding_candles(self, df, base_request):
        base_request["exit_rules"] = {"tp": 2.0, "sl": 1.0, "max_holding_candles": 10}
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            mock_dp.fetch_historical_data.return_value = None
            result = run_multi_indicator_backtest(base_request)

        assert isinstance(result, BacktestResult)

    def test_signal_exit_rule(self, df, base_request):
        base_request["exit_rules"] = {
            "tp": None,
            "sl": None,
            "signal_exit": {
                "conditions": [{"id": "c1", "indicatorId": "sma1", "condition": "ma_cross_down"}],
                "logic": "OR",
            },
        }
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            mock_dp.fetch_historical_data.return_value = None
            result = run_multi_indicator_backtest(base_request)

        assert isinstance(result, BacktestResult)

    def test_with_mocked_signals(self, df, base_request):
        base_request["lookback_bars"] = 150
        signals = _make_signals(df)
        with (
            patch("src.core.backtest_service.shared_data_provider") as mock_dp,
            patch("src.core.backtest_service.generate_multi_indicator_signals", return_value=signals),
            patch("src.core.backtest_service.MultiIndicatorEngine"),
        ):
            mock_dp.fetch_data.return_value = df
            result = run_multi_indicator_backtest(base_request)

        assert result.total_trades == 2

    def test_short_signal_with_tp_sl(self, df, base_request):
        base_request["lookback_bars"] = 150
        signals = [{"time": df.index[10], "type": "SHORT", "price": float(df.iloc[10]["close"])}]
        with (
            patch("src.core.backtest_service.shared_data_provider") as mock_dp,
            patch("src.core.backtest_service.generate_multi_indicator_signals", return_value=signals),
            patch("src.core.backtest_service.MultiIndicatorEngine"),
        ):
            mock_dp.fetch_data.return_value = df
            result = run_multi_indicator_backtest(base_request)

        assert result.total_trades == 1

    def test_historical_fetch_extends_data(self, base_request):
        small_df = _make_ohlcv(50)
        extra_chunk = _make_ohlcv(50)
        extra_chunk.index = pd.date_range("2023-11-01", periods=50, freq="D")

        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = small_df
            mock_dp.fetch_historical_data.side_effect = [extra_chunk, None]
            mock_dp._parse_timeframe.return_value = (1, "day")
            result = run_multi_indicator_backtest(base_request)

        assert isinstance(result, BacktestResult)

    def test_signal_exit_long_and_short(self, df, base_request):
        base_request["exit_rules"] = {
            "tp": None,
            "sl": None,
            "signal_exit_long": {
                "conditions": [{"id": "c1", "indicatorId": "sma1", "condition": "ma_cross_down"}],
                "logic": "OR",
            },
            "signal_exit_short": {
                "conditions": [{"id": "c2", "indicatorId": "sma1", "condition": "ma_cross_up"}],
                "logic": "OR",
            },
        }
        with patch("src.core.backtest_service.shared_data_provider") as mock_dp:
            mock_dp.fetch_data.return_value = df
            mock_dp.fetch_historical_data.return_value = None
            result = run_multi_indicator_backtest(base_request)

        assert isinstance(result, BacktestResult)

    def test_same_bar_entry_after_signal_exit(self, df, base_request):
        """A new trade can open at the same bar where the previous trade's signal exit fires.

        This is the always-in-market model used by the optimizer: regime flips
        cause the current trade to exit and the opposite-direction trade to enter
        on the same bar.
        """
        # LONG enters at bar 10, SHORT enters at bar 30
        signals = [
            {"time": df.index[10], "type": "LONG", "price": float(df.iloc[10]["close"])},
            {"time": df.index[30], "type": "SHORT", "price": float(df.iloc[30]["close"])},
        ]
        base_request["lookback_bars"] = 150
        base_request["exit_rules"] = {
            "tp": None,
            "sl": None,
            "opposite_signal": True,
            "signal_exit_long": {
                "conditions": [{"id": "c1", "indicatorId": "sma1", "condition": "ma_cross_down"}],
                "logic": "OR",
            },
            "signal_exit_short": {
                "conditions": [{"id": "c2", "indicatorId": "sma1", "condition": "ma_cross_up"}],
                "logic": "OR",
            },
        }

        mock_engine = MagicMock()

        def evaluate_rule_side_effect(rule: dict, row_idx: int) -> bool:
            # Signal exit for LONG fires at bar 30 (same bar as SHORT entry)
            cond = rule["conditions"][0]["condition"]
            if cond == "ma_cross_down":
                return row_idx == 30
            if cond == "ma_cross_up":
                return row_idx == 60
            return False

        mock_engine.evaluate_rule.side_effect = evaluate_rule_side_effect

        with (
            patch("src.core.backtest_service.shared_data_provider") as mock_dp,
            patch("src.core.backtest_service.generate_multi_indicator_signals", return_value=signals),
            patch("src.core.backtest_service.MultiIndicatorEngine", return_value=mock_engine),
        ):
            mock_dp.fetch_data.return_value = df
            result = run_multi_indicator_backtest(base_request)

        assert result.total_trades == 2
        trade_types = {t.type for t in result.trades}
        assert "LONG" in trade_types
        assert "SHORT" in trade_types

    def test_overlapping_trade_still_prevented(self, df, base_request):
        """Trades whose entry time is strictly before the previous trade's exit are skipped."""
        # LONG enters at bar 10, SHORT enters at bar 15; LONG exits at bar 20 via max_holding
        signals = [
            {"time": df.index[10], "type": "LONG", "price": float(df.iloc[10]["close"])},
            {"time": df.index[15], "type": "SHORT", "price": float(df.iloc[15]["close"])},
        ]
        base_request["lookback_bars"] = 150
        base_request["exit_rules"] = {"tp": None, "sl": None, "max_holding_candles": 10}

        with (
            patch("src.core.backtest_service.shared_data_provider") as mock_dp,
            patch("src.core.backtest_service.generate_multi_indicator_signals", return_value=signals),
            patch("src.core.backtest_service.MultiIndicatorEngine"),
        ):
            mock_dp.fetch_data.return_value = df
            result = run_multi_indicator_backtest(base_request)

        # SHORT at bar 15 should be skipped (LONG holds until bar 20)
        assert result.total_trades == 1
        assert result.trades[0].type == "LONG"
