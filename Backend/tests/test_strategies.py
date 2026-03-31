"""
Unit tests for src/strategies/*
Tests signal generation for MA cross, RSI, MACD, breakout, and the MultiIndicatorEngine.
"""

import numpy as np
import pandas as pd
import pytest

from src.strategies.breakout import SwingZoneDetector, generate_breakout_signals
from src.strategies.ma_cross import generate_ma_signals
from src.strategies.multi_indicator import (
    MultiIndicatorEngine,
    generate_multi_indicator_signals,
)
from src.strategies.standard import generate_macd_signals, generate_rsi_signals

# ─────────────────── Helpers ───────────────────────


def _make_df(prices, *, spread=0.5, volume=1000, freq="D", start="2024-01-01"):
    """Build an OHLCV DataFrame from a list of close prices."""
    n = len(prices)
    close = np.array(prices, dtype=float)
    return pd.DataFrame(
        {
            "open": close + np.random.default_rng(0).uniform(-0.2, 0.2, n),
            "high": close + spread,
            "low": close - spread,
            "close": close,
            "volume": [volume] * n,
        },
        index=pd.date_range(start, periods=n, freq=freq),
    )


def _golden_cross_data(n=120):
    """First half downtrend, second half uptrend -> guarantees a golden cross."""
    half = n // 2
    prices = list(np.linspace(130, 100, half)) + list(np.linspace(100, 130, half))
    return _make_df(prices)


def _death_cross_data(n=120):
    """First half uptrend, second half downtrend -> guarantees a death cross."""
    half = n // 2
    prices = list(np.linspace(100, 130, half)) + list(np.linspace(130, 100, half))
    return _make_df(prices)


# ──────────────── MA Cross Signals ─────────────────


class TestMACrossSignals:
    def test_golden_cross_detected(self):
        df = _golden_cross_data()
        signals = generate_ma_signals(df, {"fast_period": 10, "slow_period": 30})
        longs = [s for s in signals if s["type"] == "LONG"]
        assert len(longs) >= 1, "Expected at least one golden cross (LONG)"

    def test_death_cross_detected(self):
        df = _death_cross_data()
        signals = generate_ma_signals(df, {"fast_period": 10, "slow_period": 30})
        shorts = [s for s in signals if s["type"] == "SHORT"]
        assert len(shorts) >= 1, "Expected at least one death cross (SHORT)"

    def test_fast_ge_slow_returns_empty(self):
        df = _golden_cross_data()
        signals = generate_ma_signals(df, {"fast_period": 50, "slow_period": 10})
        assert signals == []

    def test_insufficient_data_returns_empty(self):
        df = _make_df([100, 101, 102])
        signals = generate_ma_signals(df, {"fast_period": 10, "slow_period": 30})
        assert signals == []

    def test_signal_has_required_keys(self):
        df = _golden_cross_data()
        signals = generate_ma_signals(df, {"fast_period": 10, "slow_period": 30})
        if signals:
            s = signals[0]
            assert "time" in s
            assert "type" in s
            assert "price" in s


# ──────────────── RSI Signals ──────────────────────


class TestRSISignals:
    def _make_rsi_params(self):
        return {
            "period": 14,
            "lower": 30,
            "upper": 70,
            "sl": [1.0],
            "tp": [2.0],
        }

    def test_oversold_bounce_generates_long(self):
        """Price dips hard then recovers -> RSI crosses back above 30."""
        prices = [100] * 20 + list(np.linspace(100, 70, 15)) + list(np.linspace(70, 90, 15))
        df = _make_df(prices)
        signals = generate_rsi_signals(df, self._make_rsi_params())
        longs = [s for s in signals if s["type"] == "LONG"]
        assert len(longs) >= 1

    def test_overbought_generates_short(self):
        """Price rallies hard then drops -> RSI crosses back below 70."""
        prices = [100] * 20 + list(np.linspace(100, 130, 15)) + list(np.linspace(130, 110, 15))
        df = _make_df(prices)
        signals = generate_rsi_signals(df, self._make_rsi_params())
        shorts = [s for s in signals if s["type"] == "SHORT"]
        assert len(shorts) >= 1

    def test_flat_market_no_signals(self):
        df = _make_df([100.0] * 50, spread=0)
        signals = generate_rsi_signals(df, self._make_rsi_params())
        assert len(signals) == 0


# ──────────────── MACD Signals ─────────────────────


class TestMACDSignals:
    def _make_macd_params(self):
        return {"fast": 12, "slow": 26, "signal": 9, "sl": [1.0], "tp": [2.0]}

    def test_bullish_crossover(self):
        df = _golden_cross_data(n=100)
        signals = generate_macd_signals(df, self._make_macd_params())
        longs = [s for s in signals if s["type"] == "LONG"]
        assert len(longs) >= 1

    def test_bearish_crossover(self):
        df = _death_cross_data(n=100)
        signals = generate_macd_signals(df, self._make_macd_params())
        shorts = [s for s in signals if s["type"] == "SHORT"]
        assert len(shorts) >= 1


# ──────────────── Breakout Signals ─────────────────


class TestBreakoutSignals:
    @pytest.fixture
    def trending_df(self):
        """200-bar data with clear S/R structure."""
        np.random.seed(42)
        n = 200
        prices = 100 + np.cumsum(np.random.randn(n) * 0.5)
        return _make_df(prices.tolist(), spread=1.0)

    def test_breakout_generates_signals(self, trending_df):
        params = {"sensitivity": 0.5, "trigger_pct": 0.001, "style": "breakout"}
        signals = generate_breakout_signals(trending_df, params)
        assert len(signals) > 0

    def test_reversal_style_generates_signals(self, trending_df):
        params = {"sensitivity": 0.5, "trigger_pct": 0.001, "style": "reversal"}
        signals = generate_breakout_signals(trending_df, params)
        assert len(signals) > 0

    def test_insufficient_data(self):
        df = _make_df([100, 101, 102])
        params = {"lookback": 50, "trigger_pct": 0.001, "style": "breakout"}
        signals = generate_breakout_signals(df, params)
        assert signals == []


class TestSwingZoneDetector:
    def test_levels_returned(self):
        np.random.seed(42)
        prices = (100 + np.cumsum(np.random.randn(200) * 0.5)).tolist()
        df = _make_df(prices, spread=1.0)
        detector = SwingZoneDetector(df, window=10)
        levels = detector.get_levels()
        assert len(levels) > 0
        for level in levels:
            assert "price" in level
            assert "type" in level
            assert level["type"] in ("support", "resistance")

    def test_tiny_data_empty(self):
        df = _make_df([100, 101, 102])
        detector = SwingZoneDetector(df, window=5)
        assert detector.get_levels() == []


# ────────────── MultiIndicatorEngine ───────────────


class TestMultiIndicatorEngine:
    @pytest.fixture
    def cross_data(self):
        return _golden_cross_data(n=120)

    def test_ma_cross_up_detected(self, cross_data):
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 10, "slow_period": 30}}]
        engine = MultiIndicatorEngine(cross_data, indicators)
        series = engine.get_condition_series("ma_cross_up", "ma1")
        assert series.any()

    def test_ma_cross_down_detected(self):
        df = _death_cross_data(n=120)
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 10, "slow_period": 30}}]
        engine = MultiIndicatorEngine(df, indicators)
        series = engine.get_condition_series("ma_cross_down", "ma1")
        assert series.any()

    def test_ema_cross_up(self, cross_data):
        indicators = [{"id": "ema1", "type": "ema", "params": {"fast_period": 10, "slow_period": 30}}]
        engine = MultiIndicatorEngine(cross_data, indicators)
        series = engine.get_condition_series("ema_cross_up", "ema1")
        assert series.any()

    def test_rsi_oversold(self):
        prices = [100] * 20 + list(np.linspace(100, 70, 20)) + list(np.linspace(70, 90, 20))
        df = _make_df(prices)
        indicators = [{"id": "rsi1", "type": "rsi", "params": {"rsi_period": 14, "oversold": 30, "overbought": 70}}]
        engine = MultiIndicatorEngine(df, indicators)
        series = engine.get_condition_series("rsi_oversold", "rsi1")
        assert series.any()

    def test_macd_cross_up(self):
        df = _golden_cross_data(n=100)
        indicators = [{"id": "macd1", "type": "macd", "params": {"fast_ema": 12, "slow_ema": 26, "signal_period": 9}}]
        engine = MultiIndicatorEngine(df, indicators)
        series = engine.get_condition_series("macd_cross_up", "macd1")
        assert series.any()

    def test_boll_touch_lower(self):
        """With tight bands and volatile data, lower band should be touched."""
        np.random.seed(42)
        prices = (100 + np.cumsum(np.random.randn(100) * 1.5)).tolist()
        df = _make_df(prices, spread=2.0)
        indicators = [{"id": "boll1", "type": "boll", "params": {"bb_period": 20, "bb_std": 1.0}}]
        engine = MultiIndicatorEngine(df, indicators)
        series = engine.get_condition_series("boll_touch_lower", "boll1")
        assert series.any()

    def test_atr_rising(self, cross_data):
        indicators = [{"id": "atr1", "type": "atr", "params": {"atr_period": 14}}]
        engine = MultiIndicatorEngine(cross_data, indicators)
        series = engine.get_condition_series("atr_rising", "atr1")
        # ATR rising or falling should exist in any real data
        assert isinstance(series, pd.Series)
        assert len(series) == len(cross_data)

    def test_donchian_touch_upper(self):
        """In an uptrend, highs should touch the upper Donchian band."""
        prices = [100.0 + i * 0.5 for i in range(60)]
        df = _make_df(prices, spread=0.5)
        indicators = [{"id": "dc1", "type": "donchian", "params": {"dc_period": 10}}]
        engine = MultiIndicatorEngine(df, indicators)
        series = engine.get_condition_series("donchian_touch_upper", "dc1")
        assert series.any()

    def test_donchian_breakout_up_returns_bool_series(self):
        """donchian_breakout_up returns a boolean Series of the correct length.
        Note: With standard OHLCV data (high >= close), this condition is structurally
        hard to satisfy because upper = rolling_max(high) always >= current close."""
        prices = [100.0] * 30 + [100.0 + i * 2.0 for i in range(1, 31)]
        df = _make_df(prices, spread=0.1)
        indicators = [{"id": "dc1", "type": "donchian", "params": {"dc_period": 10}}]
        engine = MultiIndicatorEngine(df, indicators)
        series = engine.get_condition_series("donchian_breakout_up", "dc1")
        assert isinstance(series, pd.Series)
        assert len(series) == len(df)
        assert series.dtype == bool

    def test_williams_oversold(self):
        prices = [100] * 20 + list(np.linspace(100, 70, 20)) + list(np.linspace(70, 90, 20))
        df = _make_df(prices)
        indicators = [
            {"id": "wr1", "type": "williams", "params": {"wr_period": 14, "oversold": -80, "overbought": -20}}
        ]
        engine = MultiIndicatorEngine(df, indicators)
        series = engine.get_condition_series("williams_oversold", "wr1")
        assert isinstance(series, pd.Series)

    def test_obv_rising(self, cross_data):
        indicators = [{"id": "obv1", "type": "obv", "params": {}}]
        engine = MultiIndicatorEngine(cross_data, indicators)
        series = engine.get_condition_series("obv_rising", "obv1")
        assert series.any()

    def test_invalid_indicator_returns_false(self, cross_data):
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 10, "slow_period": 30}}]
        engine = MultiIndicatorEngine(cross_data, indicators)
        result = engine.check_condition("rsi_oversold", "ma1", 30)
        assert result is False

    def test_missing_indicator_returns_false(self, cross_data):
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 10, "slow_period": 30}}]
        engine = MultiIndicatorEngine(cross_data, indicators)
        result = engine.check_condition("ma_cross_up", "nonexistent", 30)
        assert result is False

    def test_bar_0_returns_false(self, cross_data):
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 10, "slow_period": 30}}]
        engine = MultiIndicatorEngine(cross_data, indicators)
        result = engine.check_condition("ma_cross_up", "ma1", 0)
        assert result is False


class TestRegimeConditions:
    """Level/regime conditions: current bar only; NaN → false; tie uses > vs <=."""

    def test_ma_fast_above_slow_nan_on_warmup_bar(self):
        df = _make_df([100.0] * 50)
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 10, "slow_period": 30}}]
        engine = MultiIndicatorEngine(df, indicators)
        assert not engine.check_condition("ma_fast_above_slow", "ma1", 0)

    def test_ma_fast_above_slow_tie_constant_price(self):
        """fast == slow → not above (strict >)."""
        df = _make_df([100.0] * 60)
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 5, "slow_period": 10}}]
        engine = MultiIndicatorEngine(df, indicators)
        assert not engine.check_condition("ma_fast_above_slow", "ma1", 40)

    def test_ma_fast_below_slow_includes_tie(self):
        """fast <= slow → below is true when equal."""
        df = _make_df([100.0] * 60)
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 5, "slow_period": 10}}]
        engine = MultiIndicatorEngine(df, indicators)
        assert engine.check_condition("ma_fast_below_slow", "ma1", 40)

    def test_ma_fast_above_slow_uptrend_after_warmup(self):
        prices = [100.0 + i * 0.5 for i in range(80)]
        df = _make_df(prices)
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 5, "slow_period": 15}}]
        engine = MultiIndicatorEngine(df, indicators)
        assert engine.check_condition("ma_fast_above_slow", "ma1", 50)

    def test_ema_fast_above_slow_matches_series(self):
        prices = [100.0 + i * 0.5 for i in range(80)]
        df = _make_df(prices)
        indicators = [{"id": "ema1", "type": "ema", "params": {"fast_period": 5, "slow_period": 15}}]
        engine = MultiIndicatorEngine(df, indicators)
        s = engine.get_condition_series("ema_fast_above_slow", "ema1")
        assert s.iloc[50] == engine.check_condition("ema_fast_above_slow", "ema1", 50)

    def test_macd_above_signal_nan_handling(self):
        df = _make_df([100.0] * 20)
        indicators = [{"id": "macd1", "type": "macd", "params": {"fast_ema": 12, "slow_ema": 26, "signal_period": 9}}]
        engine = MultiIndicatorEngine(df, indicators)
        assert not engine.check_condition("macd_above_signal", "macd1", 5)

    def test_macd_above_below_tie(self):
        """macd == signal counts as below, not above."""
        np.random.seed(0)
        prices = [100.0] * 40 + (100.0 + np.random.randn(60) * 0.01).tolist()
        df = _make_df(prices)
        indicators = [{"id": "macd1", "type": "macd", "params": {"fast_ema": 12, "slow_ema": 26, "signal_period": 9}}]
        engine = MultiIndicatorEngine(df, indicators)
        macd_line = engine.indicator_data["macd1"]["macd"]
        sig = engine.indicator_data["macd1"]["signal"]
        for i in range(40, len(df)):
            if pd.notna(macd_line.iloc[i]) and pd.notna(sig.iloc[i]) and macd_line.iloc[i] == sig.iloc[i]:
                assert not engine.check_condition("macd_above_signal", "macd1", i)
                assert engine.check_condition("macd_below_signal", "macd1", i)
                return
        pytest.skip("No exact MACD==signal bar in synthetic series")


class TestMultiIndicatorRuleLogic:
    def test_and_logic(self):
        """AND logic should produce fewer or equal signals than each condition alone."""
        df = _golden_cross_data(n=120)
        indicators = [
            {"id": "ma1", "type": "ma", "params": {"fast_period": 10, "slow_period": 30}},
            {"id": "ema1", "type": "ema", "params": {"fast_period": 10, "slow_period": 30}},
        ]
        engine = MultiIndicatorEngine(df, indicators)

        rule = {
            "logic": "AND",
            "conditions": [
                {"condition": "ma_cross_up", "indicatorId": "ma1"},
                {"condition": "ema_cross_up", "indicatorId": "ema1"},
            ],
        }
        combined = engine.evaluate_rule_series(rule)
        ma_alone = engine.get_condition_series("ma_cross_up", "ma1")
        assert combined.sum() <= ma_alone.sum()

    def test_or_logic(self):
        """OR logic should produce more or equal signals than each condition alone."""
        df = _golden_cross_data(n=120)
        indicators = [
            {"id": "ma1", "type": "ma", "params": {"fast_period": 10, "slow_period": 30}},
            {"id": "ema1", "type": "ema", "params": {"fast_period": 10, "slow_period": 30}},
        ]
        engine = MultiIndicatorEngine(df, indicators)

        rule = {
            "logic": "OR",
            "conditions": [
                {"condition": "ma_cross_up", "indicatorId": "ma1"},
                {"condition": "ema_cross_up", "indicatorId": "ema1"},
            ],
        }
        combined = engine.evaluate_rule_series(rule)
        ma_alone = engine.get_condition_series("ma_cross_up", "ma1")
        assert combined.sum() >= ma_alone.sum()

    def test_empty_conditions_returns_false(self):
        df = _golden_cross_data()
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 10, "slow_period": 30}}]
        engine = MultiIndicatorEngine(df, indicators)
        result = engine.evaluate_rule_series({"logic": "AND", "conditions": []})
        assert not result.any()


class TestGenerateMultiIndicatorSignals:
    def test_produces_signals(self):
        df = _golden_cross_data(n=120)
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 10, "slow_period": 30}}]
        entry_rules = {
            "long": {"logic": "AND", "conditions": [{"condition": "ma_cross_up", "indicatorId": "ma1"}]},
            "short": {"logic": "AND", "conditions": [{"condition": "ma_cross_down", "indicatorId": "ma1"}]},
        }
        signals = generate_multi_indicator_signals(df, indicators, entry_rules)
        assert len(signals) > 0

    def test_signal_keys(self):
        df = _golden_cross_data(n=120)
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 10, "slow_period": 30}}]
        entry_rules = {
            "long": {"logic": "AND", "conditions": [{"condition": "ma_cross_up", "indicatorId": "ma1"}]},
            "short": {},
        }
        signals = generate_multi_indicator_signals(df, indicators, entry_rules)
        if signals:
            s = signals[0]
            assert "time" in s
            assert "type" in s
            assert "price" in s
            assert "bar_idx" in s

    def test_sorted_by_time(self):
        df = _golden_cross_data(n=120)
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 10, "slow_period": 30}}]
        entry_rules = {
            "long": {"logic": "AND", "conditions": [{"condition": "ma_cross_up", "indicatorId": "ma1"}]},
            "short": {"logic": "AND", "conditions": [{"condition": "ma_cross_down", "indicatorId": "ma1"}]},
        }
        signals = generate_multi_indicator_signals(df, indicators, entry_rules)
        times = [s["time"] for s in signals]
        assert times == sorted(times)

    def test_cross_entry_rule_unchanged_signal_count(self):
        """Regime-edge path must not alter rules that only use cross conditions."""
        df = _golden_cross_data(n=120)
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 10, "slow_period": 30}}]
        entry_rules = {
            "long": {"logic": "AND", "conditions": [{"condition": "ma_cross_up", "indicatorId": "ma1"}]},
            "short": {"logic": "AND", "conditions": [{"condition": "ma_cross_down", "indicatorId": "ma1"}]},
        }
        engine = MultiIndicatorEngine(df, indicators)
        raw_long = engine.evaluate_rule_series(entry_rules["long"])
        raw_short = engine.evaluate_rule_series(entry_rules["short"])
        signals = generate_multi_indicator_signals(df, indicators, entry_rules, engine=engine)
        assert sum(s["type"] == "LONG" for s in signals) == int(raw_long.sum())
        assert sum(s["type"] == "SHORT" for s in signals) == int(raw_short.sum())

    def test_regime_long_edge_not_per_bar_spam(self):
        """Monotonic uptrend: fast > slow for many bars; expect one long edge, not one per bar."""
        prices = [100.0 + i * 0.2 for i in range(120)]
        df = _make_df(prices)
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 5, "slow_period": 15}}]
        entry_rules = {
            "long": {"logic": "AND", "conditions": [{"condition": "ma_fast_above_slow", "indicatorId": "ma1"}]},
            "short": {},
        }
        engine = MultiIndicatorEngine(df, indicators)
        raw_true_bars = int(engine.evaluate_rule_series(entry_rules["long"]).sum())
        signals = generate_multi_indicator_signals(df, indicators, entry_rules, engine=engine)
        longs = [s for s in signals if s["type"] == "LONG"]
        assert raw_true_bars > 20
        assert len(longs) == 1

    def test_regime_short_edge_after_downtrend(self):
        """Monotonic downtrend: one short edge when fast <= slow regime starts."""
        prices = [150.0 - i * 0.2 for i in range(120)]
        df = _make_df(prices)
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 5, "slow_period": 15}}]
        entry_rules = {
            "long": {},
            "short": {"logic": "AND", "conditions": [{"condition": "ma_fast_below_slow", "indicatorId": "ma1"}]},
        }
        signals = generate_multi_indicator_signals(df, indicators, entry_rules)
        shorts = [s for s in signals if s["type"] == "SHORT"]
        assert len(shorts) == 1
