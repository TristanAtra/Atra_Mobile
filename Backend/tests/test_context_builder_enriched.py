"""
Tests for the enriched context builder sections:
Volume Analysis, Rate of Change, and Recent Candle Analysis.
"""

import numpy as np
import pandas as pd
import pytest

from src.core.ai.context_builder import prepare_market_context


class TestVolumeAnalysisSection:
    """Verify the VOLUME ANALYSIS section is present and correct."""

    def test_contains_volume_analysis(self, ohlcv_df: pd.DataFrame) -> None:
        result = prepare_market_context(ohlcv_df, "AAPL", "1d")
        assert "VOLUME ANALYSIS" in result

    def test_volume_analysis_has_current_and_avg(self, ohlcv_df: pd.DataFrame) -> None:
        result = prepare_market_context(ohlcv_df, "AAPL", "1d")
        assert "Current Volume:" in result
        assert "20-bar Avg Volume:" in result

    def test_volume_analysis_has_relative_volume(self, ohlcv_df: pd.DataFrame) -> None:
        result = prepare_market_context(ohlcv_df, "AAPL", "1d")
        assert "Relative Volume:" in result
        assert "% of average" in result

    def test_volume_analysis_has_trend(self, ohlcv_df: pd.DataFrame) -> None:
        result = prepare_market_context(ohlcv_df, "AAPL", "1d")
        assert "Volume Trend:" in result

    def test_constant_volume_relative_near_100(self) -> None:
        """When all bars have the same volume, relative volume ≈ 100%."""
        n = 50
        np.random.seed(99)
        close = 100.0 + np.cumsum(np.random.randn(n) * 0.5)
        df = pd.DataFrame(
            {
                "open": close + np.random.randn(n) * 0.1,
                "high": close + 0.5,
                "low": close - 0.5,
                "close": close,
                "volume": [5000.0] * n,
            },
            index=pd.date_range("2024-01-01", periods=n, freq="D"),
        )
        result = prepare_market_context(df, "TEST", "1d")
        assert "Relative Volume: 100.00% of average" in result


class TestRateOfChangeSection:
    """Verify the RATE OF CHANGE section is present and correct."""

    def test_contains_rate_of_change(self, ohlcv_df: pd.DataFrame) -> None:
        result = prepare_market_context(ohlcv_df, "AAPL", "1d")
        assert "RATE OF CHANGE" in result

    def test_rate_of_change_has_roc_values(self, ohlcv_df: pd.DataFrame) -> None:
        result = prepare_market_context(ohlcv_df, "AAPL", "1d")
        assert "Price ROC(5):" in result
        assert "Price ROC(10):" in result

    def test_rate_of_change_has_rsi_roc(self, ohlcv_df: pd.DataFrame) -> None:
        result = prepare_market_context(ohlcv_df, "AAPL", "1d")
        assert "RSI ROC(5):" in result


class TestCandleAnalysisSection:
    """Verify the RECENT CANDLE ANALYSIS section is present and correct."""

    def test_contains_candle_analysis(self, ohlcv_df: pd.DataFrame) -> None:
        result = prepare_market_context(ohlcv_df, "AAPL", "1d")
        assert "RECENT CANDLE ANALYSIS" in result

    def test_candle_analysis_has_labels(self, ohlcv_df: pd.DataFrame) -> None:
        result = prepare_market_context(ohlcv_df, "AAPL", "1d")
        assert "Last 3 candles:" in result
        for label in ("bullish", "bearish", "doji"):
            if label in result:
                break
        else:
            pytest.fail("Expected at least one candle label (bullish/bearish/doji)")

    def test_candle_analysis_has_body_ratio(self, ohlcv_df: pd.DataFrame) -> None:
        result = prepare_market_context(ohlcv_df, "AAPL", "1d")
        assert "Average body-to-range ratio" in result


class TestShortDataFrame:
    """Edge case: only 5 bars — some sections may have insufficient data."""

    @pytest.fixture()
    def short_df(self) -> pd.DataFrame:
        n = 5
        return pd.DataFrame(
            {
                "open": [100.0, 101.0, 102.0, 101.5, 103.0],
                "high": [101.0, 102.0, 103.0, 102.5, 104.0],
                "low": [99.0, 100.0, 101.0, 100.5, 102.0],
                "close": [100.5, 101.5, 102.5, 101.0, 103.5],
                "volume": [1000.0, 1100.0, 1200.0, 900.0, 1300.0],
            },
            index=pd.date_range("2024-01-01", periods=n, freq="D"),
        )

    def test_short_df_has_volume_analysis(self, short_df: pd.DataFrame) -> None:
        result = prepare_market_context(short_df, "SHORT", "1h")
        assert "VOLUME ANALYSIS" in result

    def test_short_df_has_rate_of_change(self, short_df: pd.DataFrame) -> None:
        result = prepare_market_context(short_df, "SHORT", "1h")
        assert "RATE OF CHANGE" in result
        assert "Price ROC(10): N/A%" in result

    def test_short_df_has_candle_analysis(self, short_df: pd.DataFrame) -> None:
        result = prepare_market_context(short_df, "SHORT", "1h")
        assert "RECENT CANDLE ANALYSIS" in result
        assert "Last 3 candles:" in result

    def test_short_df_volume_insufficient_avg(self, short_df: pd.DataFrame) -> None:
        """With only 5 bars, SMA(20) for volume will be NaN → insufficient."""
        result = prepare_market_context(short_df, "SHORT", "1h")
        assert "20-bar Avg Volume: insufficient data" in result
