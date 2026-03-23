"""
Unit tests for src/core/indicators.py
Tests all 9 indicator functions with deterministic data and known-good values.
"""

import pandas as pd
import pytest

from src.core.indicators import (
    calculate_atr,
    calculate_bollinger,
    calculate_donchian,
    calculate_ema,
    calculate_macd,
    calculate_obv,
    calculate_rsi,
    calculate_sma,
    calculate_williams_r,
)

# ───────────────────────────── SMA ─────────────────────────────


class TestSMA:
    def test_known_values(self):
        """SMA of [1,2,3,4,5] with window=3 should give [NaN, NaN, 2, 3, 4]."""
        series = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        result = calculate_sma(series, 3)
        assert pd.isna(result.iloc[0])
        assert pd.isna(result.iloc[1])
        assert result.iloc[2] == pytest.approx(2.0)
        assert result.iloc[3] == pytest.approx(3.0)
        assert result.iloc[4] == pytest.approx(4.0)

    def test_warmup_nans(self, simple_series):
        """First (window - 1) values should be NaN."""
        window = 10
        result = calculate_sma(simple_series, window)
        assert result.iloc[: window - 1].isna().all()
        assert result.iloc[window - 1 :].notna().all()

    def test_length_preserved(self, simple_series):
        """Output length must match input length."""
        result = calculate_sma(simple_series, 5)
        assert len(result) == len(simple_series)

    def test_window_1_equals_input(self, simple_series):
        """SMA with window=1 should equal the original series."""
        result = calculate_sma(simple_series, 1)
        pd.testing.assert_series_equal(result, simple_series, check_names=False)


# ───────────────────────────── EMA ─────────────────────────────


class TestEMA:
    def test_length_preserved(self, simple_series):
        result = calculate_ema(simple_series, 10)
        assert len(result) == len(simple_series)

    def test_no_nans(self, simple_series):
        """EMA (adjust=False) should not produce NaN values."""
        result = calculate_ema(simple_series, 10)
        assert result.notna().all()

    def test_window_1_equals_input(self, simple_series):
        """EMA with span=1 should equal the original series."""
        result = calculate_ema(simple_series, 1)
        pd.testing.assert_series_equal(result, simple_series, check_names=False)

    def test_responds_to_recent_prices(self):
        """EMA should weight recent values more heavily than SMA."""
        series = pd.Series([10.0] * 20 + [20.0] * 5)
        ema = calculate_ema(series, 10)
        sma = calculate_sma(series, 10)
        # After a jump, EMA should be closer to 20 than SMA
        assert ema.iloc[-1] > sma.iloc[-1]


# ───────────────────────────── RSI ─────────────────────────────


class TestRSI:
    def test_all_gains_returns_100(self, monotonic_up_series):
        """A strictly rising series should produce RSI = 100 (after warmup)."""
        result = calculate_rsi(monotonic_up_series, period=14)
        valid = result.iloc[15:]  # skip warmup
        assert (valid == 100.0).all()

    def test_range_bounds(self, simple_series):
        """RSI values must always be in [0, 100]."""
        result = calculate_rsi(simple_series, period=14)
        valid = result.dropna()
        assert (valid >= 0).all() and (valid <= 100).all()

    def test_length_preserved(self, simple_series):
        result = calculate_rsi(simple_series, period=14)
        assert len(result) == len(simple_series)

    def test_flat_series_returns_100(self, flat_series):
        """When price never changes, diff is 0 everywhere. Gain/loss are both 0.
        Division by zero path fills NaN with 100."""
        result = calculate_rsi(flat_series, period=14)
        valid = result.iloc[15:]
        assert (valid == 100.0).all()


# ───────────────────────────── MACD ────────────────────────────


class TestMACD:
    def test_returns_three_series(self, simple_series):
        macd_line, signal_line, histogram = calculate_macd(simple_series)
        assert isinstance(macd_line, pd.Series)
        assert isinstance(signal_line, pd.Series)
        assert isinstance(histogram, pd.Series)

    def test_histogram_identity(self, simple_series):
        """Histogram must equal macd_line - signal_line at every point."""
        macd_line, signal_line, histogram = calculate_macd(simple_series)
        expected = macd_line - signal_line
        pd.testing.assert_series_equal(histogram, expected, check_names=False)

    def test_length_preserved(self, simple_series):
        macd_line, signal_line, histogram = calculate_macd(simple_series)
        assert len(macd_line) == len(simple_series)
        assert len(signal_line) == len(simple_series)
        assert len(histogram) == len(simple_series)

    def test_flat_series_macd_near_zero(self, flat_series):
        """When price is constant, fast and slow EMA converge -> MACD near 0."""
        macd_line, signal_line, histogram = calculate_macd(flat_series)
        assert abs(macd_line.iloc[-1]) < 1e-6
        assert abs(histogram.iloc[-1]) < 1e-6


# ──────────────────────── Bollinger Bands ──────────────────────


class TestBollinger:
    def test_returns_three_series(self, simple_series):
        upper, middle, lower = calculate_bollinger(simple_series)
        assert isinstance(upper, pd.Series)
        assert isinstance(middle, pd.Series)
        assert isinstance(lower, pd.Series)

    def test_band_ordering(self, simple_series):
        """upper >= middle >= lower at every valid point."""
        upper, middle, lower = calculate_bollinger(simple_series, period=10)
        valid_mask = upper.notna() & middle.notna() & lower.notna()
        assert (upper[valid_mask] >= middle[valid_mask]).all()
        assert (middle[valid_mask] >= lower[valid_mask]).all()

    def test_middle_equals_sma(self, simple_series):
        """Middle band should be identical to the SMA."""
        upper, middle, lower = calculate_bollinger(simple_series, period=10)
        sma = calculate_sma(simple_series, 10)
        pd.testing.assert_series_equal(middle, sma, check_names=False)

    def test_band_symmetry(self, simple_series):
        """Upper and lower should be equidistant from middle."""
        upper, middle, lower = calculate_bollinger(simple_series, period=10)
        valid_mask = upper.notna()
        upper_dist = (upper - middle)[valid_mask]
        lower_dist = (middle - lower)[valid_mask]
        pd.testing.assert_series_equal(upper_dist, lower_dist, check_names=False)


# ───────────────────────────── ATR ─────────────────────────────


class TestATR:
    def test_non_negative(self, ohlcv_df):
        """ATR should never be negative."""
        result = calculate_atr(ohlcv_df, period=14)
        assert (result.dropna() >= 0).all()

    def test_length_preserved(self, ohlcv_df):
        result = calculate_atr(ohlcv_df, period=14)
        assert len(result) == len(ohlcv_df)

    def test_flat_market_atr_near_zero(self, flat_ohlcv_df):
        """When H=L=C every bar, true range is 0 and ATR should be ~0."""
        result = calculate_atr(flat_ohlcv_df, period=5)
        assert result.iloc[-1] == pytest.approx(0.0, abs=1e-10)


# ──────────────────────── Donchian Channels ────────────────────


class TestDonchian:
    def test_upper_is_rolling_max_high(self, ohlcv_df):
        """Upper band should equal rolling max of high."""
        upper, middle, lower = calculate_donchian(ohlcv_df, period=10)
        expected_upper = ohlcv_df["high"].rolling(window=10).max()
        pd.testing.assert_series_equal(upper, expected_upper, check_names=False)

    def test_lower_is_rolling_min_low(self, ohlcv_df):
        """Lower band should equal rolling min of low."""
        upper, middle, lower = calculate_donchian(ohlcv_df, period=10)
        expected_lower = ohlcv_df["low"].rolling(window=10).min()
        pd.testing.assert_series_equal(lower, expected_lower, check_names=False)

    def test_middle_is_average(self, ohlcv_df):
        """Middle band should be (upper + lower) / 2."""
        upper, middle, lower = calculate_donchian(ohlcv_df, period=10)
        expected_middle = (upper + lower) / 2
        pd.testing.assert_series_equal(middle, expected_middle, check_names=False)

    def test_ordering(self, ohlcv_df):
        """upper >= middle >= lower at every valid point."""
        upper, middle, lower = calculate_donchian(ohlcv_df, period=10)
        valid = upper.notna()
        assert (upper[valid] >= middle[valid]).all()
        assert (middle[valid] >= lower[valid]).all()


# ──────────────────────── Williams %R ──────────────────────────


class TestWilliamsR:
    def test_range_bounds(self, ohlcv_df):
        """Williams %R must be in [-100, 0]."""
        result = calculate_williams_r(ohlcv_df, period=14)
        valid = result.dropna()
        assert (valid >= -100).all() and (valid <= 0).all()

    def test_flat_market_returns_midpoint(self, flat_ohlcv_df):
        """When H == L, denominator is 0 -> fillna(-50)."""
        result = calculate_williams_r(flat_ohlcv_df, period=5)
        valid = result.iloc[5:]
        assert (valid == -50.0).all()

    def test_length_preserved(self, ohlcv_df):
        result = calculate_williams_r(ohlcv_df, period=14)
        assert len(result) == len(ohlcv_df)


# ───────────────────────────── OBV ─────────────────────────────


class TestOBV:
    def test_with_real_volume(self, ohlcv_df):
        """OBV with actual volume data should produce non-NaN values."""
        result = calculate_obv(ohlcv_df)
        assert result.notna().all()
        assert len(result) == len(ohlcv_df)

    def test_without_volume_uses_tick_proxy(self, ohlcv_no_volume):
        """OBV should fall back to tick volume when volume column is missing."""
        result = calculate_obv(ohlcv_no_volume)
        assert result.notna().all()
        assert len(result) == len(ohlcv_no_volume)

    def test_zero_volume_uses_tick_proxy(self, ohlcv_zero_volume):
        """OBV should fall back to tick volume when all volume values are 0."""
        result = calculate_obv(ohlcv_zero_volume)
        assert result.notna().all()

    def test_cumulative_direction(self):
        """OBV should increase on up days and decrease on down days."""
        df = pd.DataFrame(
            {
                "close": [100.0, 102.0, 101.0, 104.0, 103.0],
                "volume": [1000.0, 1500.0, 1200.0, 1800.0, 1100.0],
            }
        )
        result = calculate_obv(df)
        # Bar 0: OBV = 1000 (initial)
        # Bar 1: price up   -> OBV = 1000 + 1500 = 2500
        # Bar 2: price down -> OBV = 2500 - 1200 = 1300
        # Bar 3: price up   -> OBV = 1300 + 1800 = 3100
        # Bar 4: price down -> OBV = 3100 - 1100 = 2000
        assert result.iloc[0] == pytest.approx(1000.0)
        assert result.iloc[1] == pytest.approx(2500.0)
        assert result.iloc[2] == pytest.approx(1300.0)
        assert result.iloc[3] == pytest.approx(3100.0)
        assert result.iloc[4] == pytest.approx(2000.0)

    def test_unchanged_price_keeps_obv(self):
        """When price is unchanged, OBV should stay the same."""
        df = pd.DataFrame(
            {
                "close": [100.0, 100.0, 100.0],
                "volume": [1000.0, 2000.0, 3000.0],
            }
        )
        result = calculate_obv(df)
        # Bar 0: OBV = 1000
        # Bar 1: price unchanged -> OBV stays 1000
        # Bar 2: price unchanged -> OBV stays 1000
        assert result.iloc[0] == pytest.approx(1000.0)
        assert result.iloc[1] == pytest.approx(1000.0)
        assert result.iloc[2] == pytest.approx(1000.0)
