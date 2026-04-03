"""
src/strategies/multi_indicator.py
Multi-Indicator Backtesting Engine
Supports combining multiple indicators with AND/OR logic for entry/exit rules.
"""

import logging
from typing import Any, Optional

import numpy as np
import pandas as pd

from src.core.indicators import (
    calculate_atr,
    calculate_donchian,
    calculate_ema,
    calculate_macd,
    calculate_obv,
    calculate_rsi,
    calculate_sma,
    calculate_williams_r,
)
from src.strategies.breakout import SwingZoneDetector
from src.strategies.multi_indicator_regime import entry_rule_contains_regime_condition, regime_edge_mask

logger = logging.getLogger(__name__)


class MultiIndicatorEngine:
    """Engine for multi-indicator backtesting with flexible rule evaluation."""

    def __init__(self, df: pd.DataFrame, indicators: list[dict[str, Any]]):
        """
        Initialize the multi-indicator engine.

        Args:
            df: DataFrame with OHLCV data and DatetimeIndex
            indicators: List of indicator configurations
        """
        self.df = df
        self.indicators = {ind["id"]: ind for ind in indicators}
        self.indicator_data = {}
        self.signals = {}  # Store signals per indicator per bar

        # Calculate all indicators
        self._calculate_indicators()

    def _calculate_indicators(self):
        """Calculate all indicators based on their types and params."""
        for ind_id, config in self.indicators.items():
            ind_type = config["type"]
            params = config.get("params", {})

            try:
                if ind_type == "ma":
                    fast_period = int(params.get("fast_period", 20))
                    slow_period = int(params.get("slow_period", 50))
                    self.indicator_data[ind_id] = {
                        "type": "ma",
                        "fast_ma": calculate_sma(self.df["close"], fast_period),
                        "slow_ma": calculate_sma(self.df["close"], slow_period),
                        "fast_period": fast_period,
                        "slow_period": slow_period,
                    }

                elif ind_type == "ema":
                    # Guardrails: enforce positive ints and fast < slow
                    try:
                        fast_period = int(params.get("fast_period", 12))
                    except (ValueError, TypeError):
                        fast_period = 12
                    try:
                        slow_period = int(params.get("slow_period", 26))
                    except (ValueError, TypeError):
                        slow_period = 26
                    fast_period = max(1, fast_period)
                    slow_period = max(1, slow_period)
                    if fast_period >= slow_period:
                        # Swap; if equal, bump slow
                        fast_period, slow_period = slow_period, fast_period
                        if fast_period >= slow_period:
                            slow_period = fast_period + 1

                    self.indicator_data[ind_id] = {
                        "type": "ema",
                        "fast_ema": calculate_ema(self.df["close"], fast_period),
                        "slow_ema": calculate_ema(self.df["close"], slow_period),
                        "fast_period": fast_period,
                        "slow_period": slow_period,
                    }

                elif ind_type == "rsi":
                    period = int(params.get("rsi_period", 14))
                    overbought = float(params.get("overbought", 70))
                    oversold = float(params.get("oversold", 30))
                    self.indicator_data[ind_id] = {
                        "type": "rsi",
                        "rsi": calculate_rsi(self.df["close"], period),
                        "period": period,
                        "overbought": overbought,
                        "oversold": oversold,
                    }

                elif ind_type == "sr":
                    sensitivity = max(0.1, min(1.0, float(params.get("sensitivity", 0.5))))
                    raw_window = int(33 - (sensitivity * 30))
                    # Allow windows up to 100 for major structure detection (Phase 1: Window Optimization)
                    window = max(3, min(raw_window, 100))
                    detector = SwingZoneDetector(self.df, window=window)
                    levels = detector.get_levels()
                    self.indicator_data[ind_id] = {"type": "sr", "levels": levels, "window": window}

                elif ind_type == "macd":
                    fast = int(params.get("fast_ema", 12))
                    slow = int(params.get("slow_ema", 26))
                    signal = int(params.get("signal_period", 9))
                    macd_line, signal_line, histogram = calculate_macd(
                        self.df["close"], fast=fast, slow=slow, signal=signal
                    )
                    self.indicator_data[ind_id] = {
                        "type": "macd",
                        "macd": macd_line,
                        "signal": signal_line,
                        "histogram": histogram,
                    }

                elif ind_type == "boll":
                    period = int(params.get("bb_period", 20))
                    std_dev = float(params.get("bb_std", 2.0))
                    sma = calculate_sma(self.df["close"], period)
                    std = self.df["close"].rolling(window=period).std()
                    upper = sma + (std * std_dev)
                    lower = sma - (std * std_dev)
                    self.indicator_data[ind_id] = {
                        "type": "boll",
                        "upper": upper,
                        "middle": sma,
                        "lower": lower,
                        "period": period,
                        "std": std_dev,
                    }
                elif ind_type == "atr":
                    atr_period = int(params.get("atr_period", 14))
                    atr_period = max(1, atr_period)
                    atr = calculate_atr(self.df[["high", "low", "close"]], period=atr_period)
                    self.indicator_data[ind_id] = {"type": "atr", "atr": atr, "period": atr_period}

                elif ind_type == "donchian":
                    dc_period = int(params.get("dc_period", 20))
                    dc_period = max(1, dc_period)
                    upper, middle, lower = calculate_donchian(self.df[["high", "low"]], period=dc_period)
                    self.indicator_data[ind_id] = {
                        "type": "donchian",
                        "upper": upper,
                        "middle": middle,
                        "lower": lower,
                        "period": dc_period,
                    }

                elif ind_type == "williams":
                    wr_period = int(params.get("wr_period", 14))
                    oversold = float(params.get("oversold", -80))
                    overbought = float(params.get("overbought", -20))
                    wr_period = max(1, wr_period)
                    williams_r = calculate_williams_r(self.df[["high", "low", "close"]], period=wr_period)
                    self.indicator_data[ind_id] = {
                        "type": "williams",
                        "williams_r": williams_r,
                        "period": wr_period,
                        "oversold": oversold,
                        "overbought": overbought,
                    }

                elif ind_type == "obv":
                    # OBV doesn't require parameters
                    # For forex or data without volume, uses tick volume (normalized price range) as proxy
                    obv_cols = ["close"]
                    if "volume" in self.df.columns:
                        obv_cols.append("volume")
                    if "high" in self.df.columns and "low" in self.df.columns:
                        obv_cols.extend(["high", "low"])

                    try:
                        obv = calculate_obv(self.df[obv_cols])
                        self.indicator_data[ind_id] = {"type": "obv", "obv": obv}
                    except (ValueError, KeyError) as e:
                        logger.error(f"Error calculating OBV for indicator {ind_id}: {e}")
                        self.indicator_data[ind_id] = None

            except (ValueError, KeyError, TypeError) as e:
                logger.error(f"Error calculating indicator {ind_id} ({ind_type}): {e}")
                self.indicator_data[ind_id] = None

    def check_condition(self, condition: str, indicator_id: str, bar_idx: int) -> bool:
        """
        Check if a signal condition is true at a specific bar.

        Args:
            condition: Signal condition type (e.g., 'ma_cross_up', 'rsi_oversold')
            indicator_id: ID of the indicator to check
            bar_idx: Index of the current bar

        Returns:
            True if condition is met, False otherwise
        """
        if indicator_id not in self.indicator_data or self.indicator_data[indicator_id] is None:
            return False

        ind_data = self.indicator_data[indicator_id]
        ind_type = ind_data["type"]

        if bar_idx < 0 or bar_idx >= len(self.df):
            return False

        try:
            # Regime (level) conditions: current bar only; no crossover; NaN → false.
            # Tie fast == slow: above/below use > and <= respectively (matches ±1 story).
            if condition == "ma_fast_above_slow":
                if ind_type != "ma":
                    return False
                curr_fast = ind_data["fast_ma"].iloc[bar_idx]
                curr_slow = ind_data["slow_ma"].iloc[bar_idx]
                if pd.isna(curr_fast) or pd.isna(curr_slow):
                    return False
                return bool(curr_fast > curr_slow)

            elif condition == "ma_fast_below_slow":
                if ind_type != "ma":
                    return False
                curr_fast = ind_data["fast_ma"].iloc[bar_idx]
                curr_slow = ind_data["slow_ma"].iloc[bar_idx]
                if pd.isna(curr_fast) or pd.isna(curr_slow):
                    return False
                return bool(curr_fast <= curr_slow)

            elif condition == "ema_fast_above_slow":
                if ind_type != "ema":
                    return False
                curr_fast = ind_data["fast_ema"].iloc[bar_idx]
                curr_slow = ind_data["slow_ema"].iloc[bar_idx]
                if pd.isna(curr_fast) or pd.isna(curr_slow):
                    return False
                return bool(curr_fast > curr_slow)

            elif condition == "ema_fast_below_slow":
                if ind_type != "ema":
                    return False
                curr_fast = ind_data["fast_ema"].iloc[bar_idx]
                curr_slow = ind_data["slow_ema"].iloc[bar_idx]
                if pd.isna(curr_fast) or pd.isna(curr_slow):
                    return False
                return bool(curr_fast <= curr_slow)

            elif condition == "macd_above_signal":
                if ind_type != "macd":
                    return False
                curr_macd = ind_data["macd"].iloc[bar_idx]
                curr_signal = ind_data["signal"].iloc[bar_idx]
                if pd.isna(curr_macd) or pd.isna(curr_signal):
                    return False
                return bool(curr_macd > curr_signal)

            elif condition == "macd_below_signal":
                if ind_type != "macd":
                    return False
                curr_macd = ind_data["macd"].iloc[bar_idx]
                curr_signal = ind_data["signal"].iloc[bar_idx]
                if pd.isna(curr_macd) or pd.isna(curr_signal):
                    return False
                return bool(curr_macd <= curr_signal)

            # Crossovers and other conditions need at least one prior bar.
            elif bar_idx < 1:
                return False

            if condition == "ma_cross_up":
                if ind_type != "ma":
                    return False
                prev_fast = ind_data["fast_ma"].iloc[bar_idx - 1]
                prev_slow = ind_data["slow_ma"].iloc[bar_idx - 1]
                curr_fast = ind_data["fast_ma"].iloc[bar_idx]
                curr_slow = ind_data["slow_ma"].iloc[bar_idx]
                if pd.isna(prev_fast) or pd.isna(prev_slow) or pd.isna(curr_fast) or pd.isna(curr_slow):
                    return False
                return prev_fast <= prev_slow and curr_fast > curr_slow

            elif condition == "ma_cross_down":
                if ind_type != "ma":
                    return False
                prev_fast = ind_data["fast_ma"].iloc[bar_idx - 1]
                prev_slow = ind_data["slow_ma"].iloc[bar_idx - 1]
                curr_fast = ind_data["fast_ma"].iloc[bar_idx]
                curr_slow = ind_data["slow_ma"].iloc[bar_idx]
                if pd.isna(prev_fast) or pd.isna(prev_slow) or pd.isna(curr_fast) or pd.isna(curr_slow):
                    return False
                return prev_fast >= prev_slow and curr_fast < curr_slow

            elif condition == "rsi_oversold":
                if ind_type != "rsi":
                    return False
                prev_rsi = ind_data["rsi"].iloc[bar_idx - 1]
                curr_rsi = ind_data["rsi"].iloc[bar_idx]
                oversold = ind_data["oversold"]
                if pd.isna(prev_rsi) or pd.isna(curr_rsi):
                    return False
                return prev_rsi < oversold and curr_rsi >= oversold

            elif condition == "rsi_overbought":
                if ind_type != "rsi":
                    return False
                prev_rsi = ind_data["rsi"].iloc[bar_idx - 1]
                curr_rsi = ind_data["rsi"].iloc[bar_idx]
                overbought = ind_data["overbought"]
                if pd.isna(prev_rsi) or pd.isna(curr_rsi):
                    return False
                return prev_rsi > overbought and curr_rsi <= overbought

            elif condition == "ema_cross_up":
                if ind_type != "ema":
                    return False
                prev_fast = ind_data["fast_ema"].iloc[bar_idx - 1]
                prev_slow = ind_data["slow_ema"].iloc[bar_idx - 1]
                curr_fast = ind_data["fast_ema"].iloc[bar_idx]
                curr_slow = ind_data["slow_ema"].iloc[bar_idx]
                if pd.isna(prev_fast) or pd.isna(prev_slow) or pd.isna(curr_fast) or pd.isna(curr_slow):
                    return False
                return prev_fast <= prev_slow and curr_fast > curr_slow

            elif condition == "ema_cross_down":
                if ind_type != "ema":
                    return False
                prev_fast = ind_data["fast_ema"].iloc[bar_idx - 1]
                prev_slow = ind_data["slow_ema"].iloc[bar_idx - 1]
                curr_fast = ind_data["fast_ema"].iloc[bar_idx]
                curr_slow = ind_data["slow_ema"].iloc[bar_idx]
                if pd.isna(prev_fast) or pd.isna(prev_slow) or pd.isna(curr_fast) or pd.isna(curr_slow):
                    return False
                return prev_fast >= prev_slow and curr_fast < curr_slow

            elif condition == "sr_breakout_up":
                if ind_type != "sr":
                    return False
                current_close = self.df["close"].iloc[bar_idx]
                levels = ind_data["levels"]
                window = ind_data["window"]
                # Check if price breaks above resistance
                active_levels = [l for l in levels if l["conf_index"] < bar_idx and l["type"] == "resistance"]
                if not active_levels:
                    return False
                last_res = active_levels[-1]["price"]
                return current_close > last_res

            elif condition == "sr_breakout_down":
                if ind_type != "sr":
                    return False
                current_close = self.df["close"].iloc[bar_idx]
                levels = ind_data["levels"]
                # Check if price breaks below support
                active_levels = [l for l in levels if l["conf_index"] < bar_idx and l["type"] == "support"]
                if not active_levels:
                    return False
                last_sup = active_levels[-1]["price"]
                return current_close < last_sup

            elif condition == "sr_bounce_up":
                if ind_type != "sr":
                    return False
                current_close = self.df["close"].iloc[bar_idx]
                prev_close = self.df["close"].iloc[bar_idx - 1]
                levels = ind_data["levels"]
                # Check if price bounces from support (touches support then goes up)
                active_levels = [l for l in levels if l["conf_index"] < bar_idx and l["type"] == "support"]
                if not active_levels:
                    return False
                last_sup = active_levels[-1]["price"]
                # Price was at/below support, now above
                return prev_close <= last_sup * 1.001 and current_close > last_sup

            elif condition == "sr_bounce_down":
                if ind_type != "sr":
                    return False
                current_close = self.df["close"].iloc[bar_idx]
                prev_close = self.df["close"].iloc[bar_idx - 1]
                levels = ind_data["levels"]
                # Check if price bounces from resistance (touches resistance then goes down)
                active_levels = [l for l in levels if l["conf_index"] < bar_idx and l["type"] == "resistance"]
                if not active_levels:
                    return False
                last_res = active_levels[-1]["price"]
                # Price was at/above resistance, now below
                return prev_close >= last_res * 0.999 and current_close < last_res

            elif condition == "macd_cross_up":
                if ind_type != "macd":
                    return False
                prev_macd = ind_data["macd"].iloc[bar_idx - 1]
                prev_signal = ind_data["signal"].iloc[bar_idx - 1]
                curr_macd = ind_data["macd"].iloc[bar_idx]
                curr_signal = ind_data["signal"].iloc[bar_idx]
                if pd.isna(prev_macd) or pd.isna(prev_signal) or pd.isna(curr_macd) or pd.isna(curr_signal):
                    return False
                return prev_macd <= prev_signal and curr_macd > curr_signal

            elif condition == "macd_cross_down":
                if ind_type != "macd":
                    return False
                prev_macd = ind_data["macd"].iloc[bar_idx - 1]
                prev_signal = ind_data["signal"].iloc[bar_idx - 1]
                curr_macd = ind_data["macd"].iloc[bar_idx]
                curr_signal = ind_data["signal"].iloc[bar_idx]
                if pd.isna(prev_macd) or pd.isna(prev_signal) or pd.isna(curr_macd) or pd.isna(curr_signal):
                    return False
                return prev_macd >= prev_signal and curr_macd < curr_signal

            elif condition == "boll_touch_lower":
                if ind_type != "boll":
                    return False
                current_low = self.df["low"].iloc[bar_idx]
                lower = ind_data["lower"].iloc[bar_idx]
                if pd.isna(lower):
                    return False
                return current_low <= lower

            elif condition == "boll_touch_upper":
                if ind_type != "boll":
                    return False
                current_high = self.df["high"].iloc[bar_idx]
                upper = ind_data["upper"].iloc[bar_idx]
                if pd.isna(upper):
                    return False
                return current_high >= upper

            elif condition == "atr_rising":
                if ind_type != "atr":
                    return False
                prev_atr = ind_data["atr"].iloc[bar_idx - 1]
                curr_atr = ind_data["atr"].iloc[bar_idx]
                if pd.isna(prev_atr) or pd.isna(curr_atr):
                    return False
                return curr_atr > prev_atr

            elif condition == "atr_falling":
                if ind_type != "atr":
                    return False
                prev_atr = ind_data["atr"].iloc[bar_idx - 1]
                curr_atr = ind_data["atr"].iloc[bar_idx]
                if pd.isna(prev_atr) or pd.isna(curr_atr):
                    return False
                return curr_atr < prev_atr

            elif condition == "donchian_breakout_up":
                if ind_type != "donchian":
                    return False
                prev_close = self.df["close"].iloc[bar_idx - 1]
                curr_close = self.df["close"].iloc[bar_idx]
                upper = ind_data["upper"].iloc[bar_idx]
                if pd.isna(upper) or pd.isna(prev_close) or pd.isna(curr_close):
                    return False
                # Price breaks above upper band
                return prev_close <= upper and curr_close > upper

            elif condition == "donchian_breakout_down":
                if ind_type != "donchian":
                    return False
                prev_close = self.df["close"].iloc[bar_idx - 1]
                curr_close = self.df["close"].iloc[bar_idx]
                lower = ind_data["lower"].iloc[bar_idx]
                if pd.isna(lower) or pd.isna(prev_close) or pd.isna(curr_close):
                    return False
                # Price breaks below lower band
                return prev_close >= lower and curr_close < lower

            elif condition == "donchian_touch_upper":
                if ind_type != "donchian":
                    return False
                current_high = self.df["high"].iloc[bar_idx]
                upper = ind_data["upper"].iloc[bar_idx]
                if pd.isna(upper):
                    return False
                # Price touches or exceeds upper band
                return current_high >= upper

            elif condition == "donchian_touch_lower":
                if ind_type != "donchian":
                    return False
                current_low = self.df["low"].iloc[bar_idx]
                lower = ind_data["lower"].iloc[bar_idx]
                if pd.isna(lower):
                    return False
                # Price touches or goes below lower band
                return current_low <= lower

            elif condition == "williams_oversold":
                if ind_type != "williams":
                    return False
                prev_wr = ind_data["williams_r"].iloc[bar_idx - 1]
                curr_wr = ind_data["williams_r"].iloc[bar_idx]
                oversold = ind_data["oversold"]
                if pd.isna(prev_wr) or pd.isna(curr_wr):
                    return False
                # Williams %R crosses above oversold level (from more negative to less negative)
                return prev_wr < oversold and curr_wr >= oversold

            elif condition == "williams_overbought":
                if ind_type != "williams":
                    return False
                prev_wr = ind_data["williams_r"].iloc[bar_idx - 1]
                curr_wr = ind_data["williams_r"].iloc[bar_idx]
                overbought = ind_data["overbought"]
                if pd.isna(prev_wr) or pd.isna(curr_wr):
                    return False
                # Williams %R crosses below overbought level (from less negative to more negative)
                return prev_wr > overbought and curr_wr <= overbought

            elif condition == "obv_rising":
                if ind_type != "obv":
                    return False
                if bar_idx == 0:
                    return False
                prev_obv = ind_data["obv"].iloc[bar_idx - 1]
                curr_obv = ind_data["obv"].iloc[bar_idx]
                if pd.isna(prev_obv) or pd.isna(curr_obv):
                    return False
                return curr_obv > prev_obv

            elif condition == "obv_falling":
                if ind_type != "obv":
                    return False
                if bar_idx == 0:
                    return False
                prev_obv = ind_data["obv"].iloc[bar_idx - 1]
                curr_obv = ind_data["obv"].iloc[bar_idx]
                if pd.isna(prev_obv) or pd.isna(curr_obv):
                    return False
                return curr_obv < prev_obv

            else:
                logger.warning(f"Unknown condition type: {condition}")
                return False

        except (KeyError, IndexError, TypeError) as e:
            logger.error(f"Error checking condition {condition} for indicator {indicator_id} at bar {bar_idx}: {e}")
            return False

    def get_condition_series(self, condition: str, indicator_id: str) -> pd.Series:
        """
        Vectorized: return a boolean Series (index-aligned with self.df) for the given condition.
        Used for fast entry signal generation. Bar 0 is False where crossovers require bar >= 1.
        """
        n = len(self.df)
        if n == 0:
            return pd.Series(dtype=bool)
        if indicator_id not in self.indicator_data or self.indicator_data[indicator_id] is None:
            return pd.Series(False, index=self.df.index)

        ind_data = self.indicator_data[indicator_id]
        ind_type = ind_data["type"]
        idx = self.df.index

        try:
            if condition == "ma_fast_above_slow":
                if ind_type != "ma":
                    return pd.Series(False, index=idx)
                fast, slow = ind_data["fast_ma"], ind_data["slow_ma"]
                return (fast > slow) & fast.notna() & slow.notna()

            elif condition == "ma_fast_below_slow":
                if ind_type != "ma":
                    return pd.Series(False, index=idx)
                fast, slow = ind_data["fast_ma"], ind_data["slow_ma"]
                return (fast <= slow) & fast.notna() & slow.notna()

            elif condition == "ema_fast_above_slow":
                if ind_type != "ema":
                    return pd.Series(False, index=idx)
                fast, slow = ind_data["fast_ema"], ind_data["slow_ema"]
                return (fast > slow) & fast.notna() & slow.notna()

            elif condition == "ema_fast_below_slow":
                if ind_type != "ema":
                    return pd.Series(False, index=idx)
                fast, slow = ind_data["fast_ema"], ind_data["slow_ema"]
                return (fast <= slow) & fast.notna() & slow.notna()

            elif condition == "macd_above_signal":
                if ind_type != "macd":
                    return pd.Series(False, index=idx)
                macd_line, sig = ind_data["macd"], ind_data["signal"]
                return (macd_line > sig) & macd_line.notna() & sig.notna()

            elif condition == "macd_below_signal":
                if ind_type != "macd":
                    return pd.Series(False, index=idx)
                macd_line, sig = ind_data["macd"], ind_data["signal"]
                return (macd_line <= sig) & macd_line.notna() & sig.notna()

            elif condition == "ma_cross_up":
                if ind_type != "ma":
                    return pd.Series(False, index=idx)
                fast, slow = ind_data["fast_ma"], ind_data["slow_ma"]
                prev_fast, prev_slow = fast.shift(1), slow.shift(1)
                return (prev_fast <= prev_slow) & (fast > slow) & prev_fast.notna() & fast.notna()

            elif condition == "ma_cross_down":
                if ind_type != "ma":
                    return pd.Series(False, index=idx)
                fast, slow = ind_data["fast_ma"], ind_data["slow_ma"]
                prev_fast, prev_slow = fast.shift(1), slow.shift(1)
                return (prev_fast >= prev_slow) & (fast < slow) & prev_fast.notna() & fast.notna()

            elif condition == "rsi_oversold":
                if ind_type != "rsi":
                    return pd.Series(False, index=idx)
                rsi, oversold = ind_data["rsi"], ind_data["oversold"]
                prev_rsi = rsi.shift(1)
                return (prev_rsi < oversold) & (rsi >= oversold) & prev_rsi.notna() & rsi.notna()

            elif condition == "rsi_overbought":
                if ind_type != "rsi":
                    return pd.Series(False, index=idx)
                rsi, overbought = ind_data["rsi"], ind_data["overbought"]
                prev_rsi = rsi.shift(1)
                return (prev_rsi > overbought) & (rsi <= overbought) & prev_rsi.notna() & rsi.notna()

            elif condition == "ema_cross_up":
                if ind_type != "ema":
                    return pd.Series(False, index=idx)
                fast, slow = ind_data["fast_ema"], ind_data["slow_ema"]
                prev_fast, prev_slow = fast.shift(1), slow.shift(1)
                return (prev_fast <= prev_slow) & (fast > slow) & prev_fast.notna() & fast.notna()

            elif condition == "ema_cross_down":
                if ind_type != "ema":
                    return pd.Series(False, index=idx)
                fast, slow = ind_data["fast_ema"], ind_data["slow_ema"]
                prev_fast, prev_slow = fast.shift(1), slow.shift(1)
                return (prev_fast >= prev_slow) & (fast < slow) & prev_fast.notna() & fast.notna()

            elif condition == "macd_cross_up":
                if ind_type != "macd":
                    return pd.Series(False, index=idx)
                macd, sig = ind_data["macd"], ind_data["signal"]
                prev_macd, prev_sig = macd.shift(1), sig.shift(1)
                return (prev_macd <= prev_sig) & (macd > sig) & prev_macd.notna() & macd.notna()

            elif condition == "macd_cross_down":
                if ind_type != "macd":
                    return pd.Series(False, index=idx)
                macd, sig = ind_data["macd"], ind_data["signal"]
                prev_macd, prev_sig = macd.shift(1), sig.shift(1)
                return (prev_macd >= prev_sig) & (macd < sig) & prev_macd.notna() & macd.notna()

            elif condition == "boll_touch_lower":
                if ind_type != "boll":
                    return pd.Series(False, index=idx)
                low, lower = self.df["low"], ind_data["lower"]
                return (low <= lower) & lower.notna()

            elif condition == "boll_touch_upper":
                if ind_type != "boll":
                    return pd.Series(False, index=idx)
                high, upper = self.df["high"], ind_data["upper"]
                return (high >= upper) & upper.notna()

            elif condition == "atr_rising":
                if ind_type != "atr":
                    return pd.Series(False, index=idx)
                atr = ind_data["atr"]
                return (atr > atr.shift(1)) & atr.notna() & atr.shift(1).notna()

            elif condition == "atr_falling":
                if ind_type != "atr":
                    return pd.Series(False, index=idx)
                atr = ind_data["atr"]
                return (atr < atr.shift(1)) & atr.notna() & atr.shift(1).notna()

            elif condition == "donchian_breakout_up":
                if ind_type != "donchian":
                    return pd.Series(False, index=idx)
                close, upper = self.df["close"], ind_data["upper"]
                prev_close = close.shift(1)
                return (prev_close <= upper) & (close > upper) & upper.notna() & prev_close.notna()

            elif condition == "donchian_breakout_down":
                if ind_type != "donchian":
                    return pd.Series(False, index=idx)
                close, lower = self.df["close"], ind_data["lower"]
                prev_close = close.shift(1)
                return (prev_close >= lower) & (close < lower) & lower.notna() & prev_close.notna()

            elif condition == "donchian_touch_upper":
                if ind_type != "donchian":
                    return pd.Series(False, index=idx)
                high, upper = self.df["high"], ind_data["upper"]
                return (high >= upper) & upper.notna()

            elif condition == "donchian_touch_lower":
                if ind_type != "donchian":
                    return pd.Series(False, index=idx)
                low, lower = self.df["low"], ind_data["lower"]
                return (low <= lower) & lower.notna()

            elif condition == "williams_oversold":
                if ind_type != "williams":
                    return pd.Series(False, index=idx)
                wr, oversold = ind_data["williams_r"], ind_data["oversold"]
                prev_wr = wr.shift(1)
                return (prev_wr < oversold) & (wr >= oversold) & prev_wr.notna() & wr.notna()

            elif condition == "williams_overbought":
                if ind_type != "williams":
                    return pd.Series(False, index=idx)
                wr, overbought = ind_data["williams_r"], ind_data["overbought"]
                prev_wr = wr.shift(1)
                return (prev_wr > overbought) & (wr <= overbought) & prev_wr.notna() & wr.notna()

            elif condition == "obv_rising":
                if ind_type != "obv":
                    return pd.Series(False, index=idx)
                obv = ind_data["obv"]
                return (obv > obv.shift(1)) & obv.notna() & obv.shift(1).notna()

            elif condition == "obv_falling":
                if ind_type != "obv":
                    return pd.Series(False, index=idx)
                obv = ind_data["obv"]
                return (obv < obv.shift(1)) & obv.notna() & obv.shift(1).notna()

            # S/R and any unknown: per-bar fallback
            else:
                out = pd.Series(False, index=idx)
                for i in range(1, n):
                    if self.check_condition(condition, indicator_id, i):
                        out.iloc[i] = True
                return out

        except (KeyError, IndexError, TypeError) as e:
            logger.error(f"Error in get_condition_series {condition} for {indicator_id}: {e}")
            return pd.Series(False, index=idx)

    def evaluate_rule_series(self, rule: dict[str, Any]) -> pd.Series:
        """
        Vectorized: evaluate a trade rule over all bars; returns boolean Series aligned with self.df.
        """
        conditions = rule.get("conditions", [])
        logic = rule.get("logic", "AND")
        n = len(self.df)
        if not conditions or n == 0:
            return pd.Series(False, index=self.df.index)

        series_list = []
        for cond in conditions:
            condition_type = cond.get("condition")
            indicator_id = cond.get("indicatorId")
            s = self.get_condition_series(condition_type, indicator_id)
            series_list.append(s.reindex(self.df.index, fill_value=False))

        if logic == "AND":
            out = series_list[0]
            for s in series_list[1:]:
                out = out & s
            return out
        elif logic == "OR":
            out = series_list[0]
            for s in series_list[1:]:
                out = out | s
            return out
        else:
            logger.warning(f"Unknown logic operator: {logic}")
            return pd.Series(False, index=self.df.index)

    def evaluate_rule(self, rule: dict[str, Any], bar_idx: int) -> bool:
        """
        Evaluate a trade rule (entry or exit) at a specific bar.

        Args:
            rule: TradeRule dict with 'conditions' and 'logic'
            bar_idx: Index of the current bar

        Returns:
            True if rule is satisfied, False otherwise
        """
        conditions = rule.get("conditions", [])
        logic = rule.get("logic", "AND")

        if not conditions:
            return False

        results = []
        for cond in conditions:
            condition_type = cond.get("condition")
            indicator_id = cond.get("indicatorId")
            result = self.check_condition(condition_type, indicator_id, bar_idx)
            results.append(result)

        if logic == "AND":
            return all(results)
        elif logic == "OR":
            return any(results)
        else:
            logger.warning(f"Unknown logic operator: {logic}")
            return False


def generate_multi_indicator_signals(
    df: pd.DataFrame,
    indicators: list[dict[str, Any]],
    entry_rules: dict[str, Any],
    engine: Optional["MultiIndicatorEngine"] = None,
) -> list[dict[str, Any]]:
    """
    Generate entry signals based on multi-indicator rules.

    Regime (level) conditions (e.g. ma_fast_above_slow) are evaluated per bar in
    evaluate_rule_series; this function applies regime-edge masking so we emit at
    most when the full entry rule transitions into true (including the first bar
    where it becomes true after warmup). Cross-only rules are unchanged.

    Args:
        df: DataFrame with OHLCV data and DatetimeIndex
        indicators: List of indicator configurations
        entry_rules: Entry rules dict with 'long' and 'short' TradeRule objects
        engine: Optional pre-built MultiIndicatorEngine; if None, one is created internally.

    Returns:
        List of signal dictionaries: [{'time': pd.Timestamp, 'type': 'LONG'/'SHORT', 'price': float, 'bar_idx': int}, ...].
        bar_idx is the integer position in df for use by the backtest runner.
    """
    if engine is None:
        engine = MultiIndicatorEngine(df, indicators)
    long_rule = entry_rules.get("long", {})
    short_rule = entry_rules.get("short", {})

    # Vectorized: evaluate rules over all bars, then derive signal list
    long_series = (
        engine.evaluate_rule_series(long_rule).reindex(df.index, fill_value=False)
        if long_rule and long_rule.get("conditions")
        else pd.Series(False, index=df.index)
    )
    short_series = (
        engine.evaluate_rule_series(short_rule).reindex(df.index, fill_value=False)
        if short_rule and short_rule.get("conditions")
        else pd.Series(False, index=df.index)
    )
    long_raw = long_series.fillna(False).to_numpy(dtype=bool)
    short_raw = short_series.fillna(False).to_numpy(dtype=bool)
    if entry_rule_contains_regime_condition(long_rule):
        long_mask = regime_edge_mask(long_raw)
    else:
        long_mask = long_raw
    if entry_rule_contains_regime_condition(short_rule):
        short_mask = regime_edge_mask(short_raw)
    else:
        short_mask = short_raw
    close = df["close"].values
    index = df.index

    signals = []
    for i in np.where(long_mask)[0]:
        signals.append({"time": index[i], "type": "LONG", "price": float(close[i]), "bar_idx": i})
    for i in np.where(short_mask)[0]:
        signals.append({"time": index[i], "type": "SHORT", "price": float(close[i]), "bar_idx": i})
    signals.sort(key=lambda s: s["time"])
    return signals
