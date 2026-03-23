"""
Unit tests for src/core/engine.py
Tests StrategyEngine.backtest_single_run with controlled signal functions
and deterministic data.
"""

import numpy as np
import pandas as pd
import pytest

from src.core.engine import StrategyEngine

# ─────────────────── Helpers ───────────────────────


def _make_df(prices, spread=0.5):
    """Build a simple OHLCV DataFrame from close prices."""
    n = len(prices)
    close = np.array(prices, dtype=float)
    return pd.DataFrame(
        {
            "open": close,
            "high": close + spread,
            "low": close - spread,
            "close": close,
        },
        index=pd.date_range("2024-01-01", periods=n, freq="D"),
    )


def _long_at_bar1(df, params):
    """Signal function: enter LONG on bar 1, never exit via signal."""
    signals = pd.DataFrame({"entry": 0, "exit": 0}, index=df.index)
    signals.iloc[1, signals.columns.get_loc("entry")] = 1
    return signals


def _short_at_bar1(df, params):
    """Signal function: enter SHORT on bar 1, never exit via signal."""
    signals = pd.DataFrame({"entry": 0, "exit": 0}, index=df.index)
    signals.iloc[1, signals.columns.get_loc("entry")] = -1
    return signals


def _no_signals(df, params):
    """Signal function: never enters."""
    return pd.DataFrame({"entry": 0, "exit": 0}, index=df.index)


def _long_then_signal_exit(df, params):
    """Enter LONG bar 1, signal exit bar 5."""
    signals = pd.DataFrame({"entry": 0, "exit": 0}, index=df.index)
    signals.iloc[1, signals.columns.get_loc("entry")] = 1
    signals.iloc[5, signals.columns.get_loc("exit")] = 1
    return signals


# ─────────────────── Tests ─────────────────────────


class TestEngineNoTrades:
    def test_no_signals_no_trades(self):
        df = _make_df([100 + i * 0.5 for i in range(20)])
        engine = StrategyEngine(df, symbol="AAPL")
        params = {"tp": 5.0, "sl": 2.0, "lots": 1, "leverage": 1, "asset_type": "STOCK"}
        result = engine.backtest_single_run(_no_signals, params, capital=10000)
        assert result["total_trades"] == 0
        assert result["final_balance"] == 10000


class TestEngineLong:
    def test_long_uptrend_profitable(self):
        prices = [100 + i * 0.5 for i in range(30)]
        df = _make_df(prices, spread=0.3)
        engine = StrategyEngine(df, symbol="AAPL")
        params = {"tp": 5.0, "sl": 2.0, "lots": 1, "leverage": 1, "asset_type": "STOCK"}
        result = engine.backtest_single_run(_long_at_bar1, params, capital=10000)
        assert result["total_trades"] >= 1
        assert result["total_return"] > 0

    def test_tp_hit(self):
        """With a steep uptrend, TP should be hit."""
        prices = [100 + i * 2 for i in range(20)]
        df = _make_df(prices, spread=0.1)
        engine = StrategyEngine(df, symbol="AAPL")
        params = {"tp": 3.0, "sl": 10.0, "lots": 1, "leverage": 1, "asset_type": "STOCK"}
        result = engine.backtest_single_run(_long_at_bar1, params, capital=10000)
        if result["trades"]:
            assert result["trades"][0]["Reason"] == "TP"


class TestEngineShort:
    def test_short_downtrend_profitable(self):
        prices = [100 - i * 0.5 for i in range(30)]
        df = _make_df(prices, spread=0.3)
        engine = StrategyEngine(df, symbol="AAPL")
        params = {"tp": 5.0, "sl": 2.0, "lots": 1, "leverage": 1, "asset_type": "STOCK"}
        result = engine.backtest_single_run(_short_at_bar1, params, capital=10000)
        assert result["total_trades"] >= 1
        assert result["total_return"] > 0


class TestEngineSignalExit:
    def test_signal_exit_fires(self):
        """Signal exit on bar 5 should produce a trade with reason 'Signal Exit'."""
        prices = [100 + i * 0.1 for i in range(20)]
        df = _make_df(prices, spread=0.05)
        engine = StrategyEngine(df, symbol="AAPL")
        params = {"tp": 50.0, "sl": 50.0, "lots": 1, "leverage": 1, "asset_type": "STOCK"}
        result = engine.backtest_single_run(_long_then_signal_exit, params, capital=10000)
        assert result["total_trades"] >= 1
        assert result["trades"][0]["Reason"] == "Signal Exit"


class TestEngineTrailingStop:
    def test_trailing_activates_and_locks_profit(self):
        """Price rises 3% then drops. With trail_active=2, trail_callback=1,
        the trailing stop should lock in profit above the fixed SL."""
        prices = (
            [100.0]
            + [100 + i * 1.0 for i in range(1, 6)]  # Rise to 105
            + [105 - i * 0.5 for i in range(1, 15)]  # Gradual drop
        )
        df = _make_df(prices, spread=0.3)
        engine = StrategyEngine(df, symbol="EURUSD")
        params = {
            "tp": 10.0,
            "sl": 5.0,
            "lots": 0.1,
            "leverage": 30,
            "asset_type": "FOREX",
            "trail_active": 2.0,
            "trail_callback": 1.0,
        }
        result = engine.backtest_single_run(_long_at_bar1, params, capital=10000)
        assert result["total_trades"] >= 1
        trade = result["trades"][0]
        assert trade["Reason"] in ("SL/Trail", "TP")


class TestEngineMetrics:
    def test_balance_consistency(self):
        prices = [100 + i * 0.5 for i in range(30)]
        df = _make_df(prices, spread=0.3)
        engine = StrategyEngine(df, symbol="AAPL")
        params = {"tp": 5.0, "sl": 2.0, "lots": 1, "leverage": 1, "asset_type": "STOCK"}
        result = engine.backtest_single_run(_long_at_bar1, params, capital=10000)
        expected_balance = 10000 + result["total_profit_usd"]
        assert result["final_balance"] == pytest.approx(expected_balance)

    def test_win_rate_bounds(self):
        prices = [100 + i * 0.5 for i in range(30)]
        df = _make_df(prices, spread=0.3)
        engine = StrategyEngine(df, symbol="AAPL")
        params = {"tp": 5.0, "sl": 2.0, "lots": 1, "leverage": 1, "asset_type": "STOCK"}
        result = engine.backtest_single_run(_long_at_bar1, params, capital=10000)
        assert 0 <= result["win_rate"] <= 100

    def test_max_drawdown_non_negative(self):
        prices = [100 + i * 0.5 for i in range(30)]
        df = _make_df(prices, spread=0.3)
        engine = StrategyEngine(df, symbol="AAPL")
        params = {"tp": 5.0, "sl": 2.0, "lots": 1, "leverage": 1, "asset_type": "STOCK"}
        result = engine.backtest_single_run(_long_at_bar1, params, capital=10000)
        assert result["max_drawdown"] >= 0


class TestEngineJPYNormalization:
    def test_jpy_pnl_normalized(self):
        """For USDJPY (forex), PnL should be divided by exit_price."""
        prices = [150.0 + i * 0.1 for i in range(20)]
        df = _make_df(prices, spread=0.05)
        engine = StrategyEngine(df, symbol="USDJPY")
        params = {"tp": 1.0, "sl": 0.5, "lots": 0.1, "leverage": 30, "asset_type": "FOREX"}
        result = engine.backtest_single_run(_long_at_bar1, params, capital=10000)
        if result["trades"]:
            trade = result["trades"][0]
            entry_p = trade["Entry Price"]
            exit_p = trade["Exit Price"]
            raw = (exit_p - entry_p) * 0.1 * 100000
            expected_pnl = raw / exit_p
            assert trade["PnL"] == pytest.approx(expected_pnl, rel=0.01)
