"""Tests for tool_scan_symbols in the AI agent tools module."""

from unittest.mock import patch

from src.core.ai.tools import tool_scan_symbols


class TestScanSymbols:
    def test_scans_multiple_symbols(self, ohlcv_df):
        """Scan 3 symbols, each returns valid data."""
        with patch("src.core.ai.tools.shared_data_provider") as mock_dp:
            mock_dp.get_data_stale_first.return_value = ohlcv_df

            result = tool_scan_symbols(["AAPL", "MSFT", "GOOGL"], "1d")

        assert result["scanned"] == 3
        for entry in result["symbols"]:
            assert "price" in entry
            assert "rsi" in entry
            assert "trend" in entry
            assert "near_support" in entry
            assert "near_resistance" in entry

    def test_caps_at_10_symbols(self, ohlcv_df):
        """Passing 15 symbols should only scan 10."""
        symbols = [f"SYM{i}" for i in range(15)]
        with patch("src.core.ai.tools.shared_data_provider") as mock_dp:
            mock_dp.get_data_stale_first.return_value = ohlcv_df

            result = tool_scan_symbols(symbols, "1d")

        assert result["scanned"] == 10

    def test_handles_missing_data(self, ohlcv_df):
        """One symbol returns None, another returns valid data."""

        def side_effect(symbol, timeframe):
            if symbol == "MISSING":
                return None
            return ohlcv_df

        with patch("src.core.ai.tools.shared_data_provider") as mock_dp:
            mock_dp.get_data_stale_first.side_effect = side_effect

            result = tool_scan_symbols(["MISSING", "AAPL"], "1d")

        assert result["scanned"] == 2
        missing = result["symbols"][0]
        assert missing["symbol"] == "MISSING"
        assert missing["error"] == "no data"
        valid = result["symbols"][1]
        assert "price" in valid
        assert "error" not in valid

    def test_invalid_timeframe(self):
        """Invalid timeframe returns an error dict."""
        result = tool_scan_symbols(["AAPL"], "3h")
        assert "error" in result

    def test_empty_symbols_list(self):
        """Empty symbols list returns scanned=0."""
        result = tool_scan_symbols([], "1d")
        assert result["scanned"] == 0
        assert result["symbols"] == []

    def test_values_plausible(self, ohlcv_df):
        """RSI is 0-100 and trend is a known value."""
        with patch("src.core.ai.tools.shared_data_provider") as mock_dp:
            mock_dp.get_data_stale_first.return_value = ohlcv_df

            result = tool_scan_symbols(["AAPL"], "1d")

        entry = result["symbols"][0]
        assert 0 <= entry["rsi"] <= 100
        assert entry["trend"] in ("above_sma50", "below_sma50", "insufficient_data")
