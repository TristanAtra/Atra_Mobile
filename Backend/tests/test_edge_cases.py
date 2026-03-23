"""
Edge case and boundary condition tests.
These verify that the system handles degenerate inputs gracefully
rather than crashing or producing nonsensical results.
"""

import numpy as np
import pandas as pd
import pytest

from src.core.engine import StrategyEngine
from src.core.indicators import (
    calculate_atr,
    calculate_bollinger,
    calculate_donchian,
    calculate_ema,
    calculate_macd,
    calculate_rsi,
    calculate_sma,
    calculate_williams_r,
)
from src.core.pnl import calculate_position_size, calculate_trade_pnl
from src.core.simulator import calculate_metrics, normalize_status
from src.strategies.breakout import SwingZoneDetector, generate_breakout_signals
from src.strategies.ma_cross import generate_ma_signals
from src.strategies.multi_indicator import MultiIndicatorEngine, generate_multi_indicator_signals

# ──────────── Helper ───────────────


def _make_df(prices, spread=0.5):
    n = len(prices)
    close = np.array(prices, dtype=float)
    return pd.DataFrame(
        {
            "open": close,
            "high": close + spread,
            "low": close - spread,
            "close": close,
            "volume": [1000.0] * n,
        },
        index=pd.date_range("2024-01-01", periods=n, freq="D"),
    )


# ────────────── Single-bar DataFrame ──────────────


class TestSingleBar:
    """The system should never crash on a 1-bar DataFrame."""

    @pytest.fixture
    def one_bar(self):
        return _make_df([100.0])

    def test_sma_one_bar(self, one_bar):
        result = calculate_sma(one_bar["close"], 1)
        assert len(result) == 1

    def test_rsi_one_bar(self, one_bar):
        result = calculate_rsi(one_bar["close"], 14)
        assert len(result) == 1

    def test_atr_one_bar(self, one_bar):
        result = calculate_atr(one_bar, period=14)
        assert len(result) == 1

    def test_ma_signals_one_bar(self, one_bar):
        signals = generate_ma_signals(one_bar, {"fast_period": 5, "slow_period": 10})
        assert signals == []

    def test_breakout_signals_one_bar(self, one_bar):
        signals = generate_breakout_signals(one_bar, {"lookback": 5, "trigger_pct": 0.001, "style": "breakout"})
        assert signals == []

    def test_swing_detector_one_bar(self, one_bar):
        """With 1 bar, window clamps to 0; detector should not crash."""
        detector = SwingZoneDetector(one_bar, window=5)
        levels = detector.get_levels()
        assert isinstance(levels, list)

    def test_multi_indicator_one_bar(self, one_bar):
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 5, "slow_period": 10}}]
        engine = MultiIndicatorEngine(one_bar, indicators)
        series = engine.get_condition_series("ma_cross_up", "ma1")
        assert len(series) == 1
        assert not series.any()

    def test_engine_one_bar(self, one_bar):
        def no_signals(df, params):
            return pd.DataFrame({"entry": 0, "exit": 0}, index=df.index)

        engine = StrategyEngine(one_bar, symbol="AAPL")
        params = {"tp": 1.0, "sl": 0.5, "lots": 1, "leverage": 1, "asset_type": "STOCK"}
        result = engine.backtest_single_run(no_signals, params, capital=10000)
        assert result["total_trades"] == 0
        assert result["final_balance"] == 10000


# ────────────── All-NaN prices ─────────────────────


class TestAllNaN:
    """Indicators should not crash on all-NaN input."""

    @pytest.fixture
    def nan_series(self):
        return pd.Series([np.nan] * 20)

    @pytest.fixture
    def nan_df(self):
        n = 20
        return pd.DataFrame(
            {
                "open": [np.nan] * n,
                "high": [np.nan] * n,
                "low": [np.nan] * n,
                "close": [np.nan] * n,
                "volume": [np.nan] * n,
            },
            index=pd.date_range("2024-01-01", periods=n, freq="D"),
        )

    def test_sma_all_nan(self, nan_series):
        result = calculate_sma(nan_series, 5)
        assert result.isna().all()

    def test_ema_all_nan(self, nan_series):
        result = calculate_ema(nan_series, 5)
        assert result.isna().all()

    def test_rsi_all_nan(self, nan_series):
        result = calculate_rsi(nan_series, 14)
        assert len(result) == 20

    def test_macd_all_nan(self, nan_series):
        macd, sig, hist = calculate_macd(nan_series)
        assert len(macd) == 20

    def test_bollinger_all_nan(self, nan_series):
        upper, middle, lower = calculate_bollinger(nan_series, period=10)
        assert upper.isna().all()

    def test_atr_all_nan(self, nan_df):
        result = calculate_atr(nan_df, period=5)
        assert len(result) == 20

    def test_williams_r_all_nan(self, nan_df):
        result = calculate_williams_r(nan_df, period=5)
        assert len(result) == 20

    def test_donchian_all_nan(self, nan_df):
        upper, middle, lower = calculate_donchian(nan_df, period=5)
        assert upper.isna().all()


# ────────────── Zero / edge capital ────────────────


class TestZeroCapital:
    def test_zero_balance_stock(self):
        """With 0 balance, can't buy any shares -> 0 units."""
        lot_size, units = calculate_position_size(0, 100.0, "AAPL", "stock")
        assert units == 0

    def test_zero_balance_forex(self):
        """With 0 balance, forex lot = 0/100000 = 0, clamped to 0.01 minimum."""
        lot_size, units = calculate_position_size(0, 1.10, "EURUSD", "forex")
        assert lot_size == 0.01
        assert units == 1000

    def test_zero_pnl(self):
        """Price diff of 0 should produce 0 P&L."""
        pnl = calculate_trade_pnl(0.0, "AAPL", "stock", 100.0, 100.0, units=100)
        assert pnl == 0.0

    def test_metrics_zero_capital(self):
        """Metrics with 0 capital should not divide by zero."""
        m = calculate_metrics([], [], 0, 0, 0.0)
        assert m["total_return"] == 0.0
        assert m["win_rate"] == 0.0


# ────────────── TP equals SL ───────────────────────


class TestTPEqualsSL:
    def test_tp_equals_sl_engine(self):
        """TP% == SL% is a valid configuration and should not crash."""
        prices = [100 + i * 0.5 for i in range(30)]
        df = _make_df(prices, spread=0.3)

        def long_bar1(df, params):
            signals = pd.DataFrame({"entry": 0, "exit": 0}, index=df.index)
            signals.iloc[1, signals.columns.get_loc("entry")] = 1
            return signals

        engine = StrategyEngine(df, symbol="AAPL")
        params = {"tp": 1.0, "sl": 1.0, "lots": 1, "leverage": 1, "asset_type": "STOCK"}
        result = engine.backtest_single_run(long_bar1, params, capital=10000)
        assert result["total_trades"] >= 0  # Should not crash


# ──────────── Empty signals list ───────────────────


class TestEmptySignals:
    def test_simulate_no_signals(self):
        """Metrics with no trades should be all zeros."""
        m = calculate_metrics([], [], 10000, 10000, 0.0)
        assert m["total_trades"] == 0 if "total_trades" in m else True
        assert m["win_rate"] == 0.0
        assert m["total_return"] == 0.0
        assert m["sharpe_ratio"] == 0.0

    def test_multi_indicator_no_matching_rules(self):
        """Entry rules that never match should produce 0 signals."""
        prices = [100.0] * 50
        df = _make_df(prices, spread=0)
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 5, "slow_period": 10}}]
        entry_rules = {
            "long": {"logic": "AND", "conditions": [{"condition": "ma_cross_up", "indicatorId": "ma1"}]},
            "short": {},
        }
        signals = generate_multi_indicator_signals(df, indicators, entry_rules)
        assert len(signals) == 0


# ──────────── Duplicate timestamps ─────────────────


class TestDuplicateTimestamps:
    def test_indicators_with_duplicate_index(self):
        """Indicators should handle duplicate timestamps without crashing."""
        idx = pd.DatetimeIndex(["2024-01-01"] * 5 + ["2024-01-02"] * 5)
        df = pd.DataFrame(
            {
                "open": [100.0] * 10,
                "high": [101.0] * 10,
                "low": [99.0] * 10,
                "close": [100.0] * 10,
                "volume": [1000.0] * 10,
            },
            index=idx,
        )
        sma = calculate_sma(df["close"], 3)
        assert len(sma) == 10

        rsi = calculate_rsi(df["close"], 5)
        assert len(rsi) == 10


# ──────── Very large lookback on small data ────────


class TestLargeLookbackSmallData:
    def test_ma_large_period_small_data(self):
        """MA period larger than data length should return empty signals."""
        df = _make_df([100 + i for i in range(20)])
        signals = generate_ma_signals(df, {"fast_period": 50, "slow_period": 100})
        assert signals == []

    def test_swing_detector_large_window(self):
        """Window larger than data should return empty levels."""
        df = _make_df([100 + i * 0.5 for i in range(10)])
        detector = SwingZoneDetector(df, window=50)
        assert detector.get_levels() == []

    def test_donchian_large_period(self):
        """Donchian with period > data length should produce all NaN."""
        df = _make_df([100 + i for i in range(5)])
        upper, middle, lower = calculate_donchian(df, period=20)
        assert upper.isna().all()


# ────────────── Negative price diff ────────────────


class TestNegativePriceDiff:
    def test_status_normalization_negative(self):
        assert normalize_status("OPEN", -0.001) == "LOSS"
        assert normalize_status("SIGNAL_EXIT", -0.001) == "LOSS"

    def test_status_normalization_positive(self):
        assert normalize_status("OPEN", 0.001) == "WIN"
        assert normalize_status("SIGNAL_EXIT", 0.001) == "WIN"

    def test_status_normalization_zero(self):
        assert normalize_status("OPEN", 0.0) == "BREAKEVEN"
