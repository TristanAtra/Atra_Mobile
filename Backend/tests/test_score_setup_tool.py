"""Tests for tool_score_setup in the AI agent tools module."""

from unittest.mock import patch

import numpy as np
import pandas as pd

from src.core.ai.tools import tool_score_setup


class TestScoreSetup:
    def test_returns_all_fields(self, ohlcv_df):
        """Result has all expected top-level fields."""
        with patch("src.core.ai.tools.shared_data_provider") as mock_dp:
            mock_dp.get_data_stale_first.return_value = ohlcv_df

            result = tool_score_setup("AAPL", "1d")

        assert "trend_score" in result
        assert "momentum_score" in result
        assert "volatility_score" in result
        assert "overall_score" in result
        assert "details" in result

    def test_scores_in_ranges(self, ohlcv_df):
        """Trend/momentum/volatility 1-5, overall 1-10."""
        with patch("src.core.ai.tools.shared_data_provider") as mock_dp:
            mock_dp.get_data_stale_first.return_value = ohlcv_df

            result = tool_score_setup("AAPL", "1d")

        assert 1 <= result["trend_score"] <= 5
        assert 1 <= result["momentum_score"] <= 5
        assert 1 <= result["volatility_score"] <= 5
        assert 1 <= result["overall_score"] <= 10

    def test_details_has_indicators(self, ohlcv_df):
        """Details dict has all expected indicator keys."""
        with patch("src.core.ai.tools.shared_data_provider") as mock_dp:
            mock_dp.get_data_stale_first.return_value = ohlcv_df

            result = tool_score_setup("AAPL", "1d")

        details = result["details"]
        expected_keys = [
            "price",
            "sma20",
            "sma50",
            "ema21",
            "rsi",
            "macd",
            "macd_signal",
            "macd_histogram",
            "bollinger_position_pct",
            "atr",
            "atr_pct",
        ]
        for key in expected_keys:
            assert key in details, f"Missing key: {key}"

    def test_error_for_missing_data(self):
        """Returns error when data provider returns None."""
        with patch("src.core.ai.tools.shared_data_provider") as mock_dp:
            mock_dp.get_data_stale_first.return_value = None

            result = tool_score_setup("AAPL", "1d")

        assert "error" in result

    def test_error_for_insufficient_bars(self):
        """Returns error when DataFrame has fewer than 50 bars."""
        np.random.seed(42)
        n = 10
        close = 100 + np.cumsum(np.random.randn(n) * 0.5)
        short_df = pd.DataFrame(
            {
                "open": close + np.random.randn(n) * 0.2,
                "high": close + np.abs(np.random.randn(n) * 0.3) + 0.1,
                "low": close - np.abs(np.random.randn(n) * 0.3) - 0.1,
                "close": close,
                "volume": np.random.randint(1000, 10000, n).astype(float),
            },
            index=pd.date_range("2024-01-01", periods=n, freq="D"),
        )
        with patch("src.core.ai.tools.shared_data_provider") as mock_dp:
            mock_dp.get_data_stale_first.return_value = short_df

            result = tool_score_setup("AAPL", "1d")

        assert "error" in result
        assert "50 bars" in result["error"]

    def test_deterministic(self, ohlcv_df):
        """Two calls with the same data produce identical scores."""
        with patch("src.core.ai.tools.shared_data_provider") as mock_dp:
            mock_dp.get_data_stale_first.return_value = ohlcv_df

            result1 = tool_score_setup("AAPL", "1d")
            result2 = tool_score_setup("AAPL", "1d")

        assert result1 == result2
