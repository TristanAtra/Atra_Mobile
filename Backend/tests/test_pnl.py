"""
Unit tests for src/core/pnl.py
Tests position sizing and P&L calculation for forex, stocks, and crypto.
"""

import math

import pytest

from src.core.pnl import calculate_position_size, calculate_trade_pnl

# ───────────────────── Position Sizing ─────────────────────


class TestPositionSizeForex:
    def test_usd_base_pair(self):
        """USDJPY with 10k balance -> lot_size = 10000/100000 = 0.1"""
        lot_size, units = calculate_position_size(10_000, 150.0, "USDJPY", "forex")
        assert lot_size == pytest.approx(0.1)
        assert units == 10_000

    def test_non_usd_base_pair(self):
        """EURUSD at 1.10 with 10k balance -> capital_in_base = 10000/1.10"""
        lot_size, units = calculate_position_size(10_000, 1.10, "EURUSD", "forex")
        expected_lot = (10_000 / 1.10) / 100_000
        assert lot_size == pytest.approx(expected_lot)
        assert units == math.floor(expected_lot * 100_000)

    def test_minimum_lot_size(self):
        """Very small balance should floor to 0.01 minimum lot."""
        lot_size, units = calculate_position_size(100, 1.10, "EURUSD", "forex")
        assert lot_size >= 0.01
        assert units >= 1000  # 0.01 * 100000

    def test_c_prefix_stripped(self):
        """Symbol with 'C:' prefix should be handled correctly."""
        lot_size, units = calculate_position_size(10_000, 150.0, "C:USDJPY", "forex")
        assert lot_size == pytest.approx(0.1)

    def test_cross_pair_sizing(self):
        """EURJPY sizing uses non-USD-base path (EUR is base, not USD).
        With 10k balance at 160.0, raw lot_size = (10000/160)/100000 = 0.000625
        which gets floored to 0.01 minimum."""
        lot_size, units = calculate_position_size(10_000, 160.0, "EURJPY", "forex")
        assert lot_size == 0.01  # Minimum lot size applies
        assert units == 1000  # 0.01 * 100000


class TestPositionSizeStockCrypto:
    def test_stock_sizing(self):
        """10k balance, $150 stock -> floor(10000/150) = 66 shares."""
        lot_size, units = calculate_position_size(10_000, 150.0, "AAPL", "stock")
        assert lot_size is None
        assert units == 66

    def test_crypto_sizing(self):
        """10k balance, BTC at $50000 -> floor(10000/50000) = 0 units."""
        lot_size, units = calculate_position_size(10_000, 50_000.0, "BTCUSD", "crypto")
        assert lot_size is None
        assert units == 0

    def test_crypto_affordable(self):
        """50k balance, ETH at $3000 -> floor(50000/3000) = 16 units."""
        lot_size, units = calculate_position_size(50_000, 3_000.0, "ETHUSD", "crypto")
        assert units == 16


# ───────────────────── P&L Calculation ─────────────────────


class TestTradePnlForex:
    def test_usd_quote_long_profit(self):
        """EURUSD long: buy 1.1000, sell 1.1050, 0.1 lot -> $500 ish"""
        lot_size = 0.1
        units = 10_000
        price_diff = 0.0050  # 50 pips
        pnl = calculate_trade_pnl(price_diff, "EURUSD", "forex", 1.1000, 1.1050, lot_size=lot_size, units=units)
        # lot_size * 100000 * price_diff = 0.1 * 100000 * 0.005 = 50
        assert pnl == pytest.approx(50.0)

    def test_usd_base_long_profit(self):
        """USDJPY long: buy 150.00, sell 150.50, 0.1 lot"""
        lot_size = 0.1
        units = 10_000
        price_diff = 0.50
        pnl = calculate_trade_pnl(price_diff, "USDJPY", "forex", 150.00, 150.50, lot_size=lot_size, units=units)
        expected = (0.50 * 0.1 * 100_000) / 150.00
        assert pnl == pytest.approx(expected, rel=1e-4)

    def test_cross_jpy_pair(self):
        """EURJPY long profit: price_diff / exit_price * lot_size * 100000"""
        lot_size = 0.1
        units = 10_000
        price_diff = 1.0
        exit_price = 161.0
        pnl = calculate_trade_pnl(price_diff, "EURJPY", "forex", 160.0, exit_price, lot_size=lot_size, units=units)
        expected = (1.0 / 161.0) * 0.1 * 100_000
        assert pnl == pytest.approx(expected, rel=1e-4)

    def test_other_cross_pair(self):
        """EURGBP uses price_diff * units."""
        units = 10_000
        price_diff = 0.0020
        pnl = calculate_trade_pnl(price_diff, "EURGBP", "forex", 0.8500, 0.8520, lot_size=0.1, units=units)
        assert pnl == pytest.approx(price_diff * units)

    def test_short_trade_negative_pnl(self):
        """Short trade where price moved against us -> negative P&L."""
        lot_size = 0.1
        units = 10_000
        price_diff = -0.0030  # Price went up (bad for short)
        pnl = calculate_trade_pnl(price_diff, "EURUSD", "forex", 1.1000, 1.1030, lot_size=lot_size, units=units)
        assert pnl < 0

    def test_lot_size_defaults_from_units(self):
        """When lot_size is None, it should be derived from units."""
        units = 10_000
        price_diff = 0.0050
        pnl = calculate_trade_pnl(price_diff, "EURUSD", "forex", 1.1000, 1.1050, lot_size=None, units=units)
        # lot_size = 10000 / 100000 = 0.1; same as explicit lot_size=0.1
        assert pnl == pytest.approx(50.0)


class TestTradePnlStockCrypto:
    def test_stock_long_profit(self):
        """Buy 100 shares at $150, sell at $155 -> $500 profit."""
        pnl = calculate_trade_pnl(5.0, "AAPL", "stock", 150.0, 155.0, units=100)
        assert pnl == pytest.approx(500.0)

    def test_stock_short_loss(self):
        """Short 100 shares at $150, price goes to $155 -> -$500."""
        pnl = calculate_trade_pnl(-5.0, "AAPL", "stock", 150.0, 155.0, units=100)
        assert pnl == pytest.approx(-500.0)

    def test_crypto_pnl(self):
        """Crypto uses same formula as stock."""
        pnl = calculate_trade_pnl(100.0, "BTCUSD", "crypto", 50_000, 50_100, units=1)
        assert pnl == pytest.approx(100.0)

    def test_zero_units_zero_pnl(self):
        """If we can't afford any units, PnL should be 0."""
        pnl = calculate_trade_pnl(5.0, "AAPL", "stock", 150.0, 155.0, units=0)
        assert pnl == 0.0
