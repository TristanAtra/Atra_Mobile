"""
Unit tests for src/core/simulator.py
Tests normalize_status, calculate_metrics, and downsample_equity_curve.
"""

import pytest

from src.core.simulator import calculate_metrics, downsample_equity_curve, normalize_status

# ───────────────── normalize_status ──────────────────


class TestNormalizeStatus:
    def test_open_positive_becomes_win(self):
        assert normalize_status("OPEN", 5.0) == "WIN"

    def test_open_negative_becomes_loss(self):
        assert normalize_status("OPEN", -3.0) == "LOSS"

    def test_open_zero_becomes_breakeven(self):
        assert normalize_status("OPEN", 0.0) == "BREAKEVEN"

    def test_signal_exit_positive_becomes_win(self):
        assert normalize_status("SIGNAL_EXIT", 0.01) == "WIN"

    def test_signal_exit_negative_becomes_loss(self):
        assert normalize_status("SIGNAL_EXIT", -0.01) == "LOSS"

    def test_win_unchanged(self):
        assert normalize_status("WIN", -5.0) == "WIN"

    def test_loss_unchanged(self):
        assert normalize_status("LOSS", 5.0) == "LOSS"


# ───────────────── calculate_metrics ─────────────────


def _make_trade(pnl, status="WIN"):
    """Create a minimal trade dict."""
    return {"pnl": pnl, "status": status}


class TestCalculateMetrics:
    def test_all_winners(self):
        trades = [_make_trade(100, "WIN"), _make_trade(50, "WIN")]
        eq = [{"time": 1, "value": 10000}, {"time": 2, "value": 10100}, {"time": 3, "value": 10150}]
        m = calculate_metrics(trades, eq, 10000, 10150, 0.0)
        assert m["win_rate"] == 100.0
        assert m["total_return"] == pytest.approx(1.5)
        assert m["profit_factor"] == 150  # gross_profit with no loss -> raw profit value
        assert m["max_drawdown"] == 0.0

    def test_mixed_trades(self):
        trades = [_make_trade(200, "WIN"), _make_trade(-80, "LOSS"), _make_trade(50, "WIN")]
        eq = [
            {"time": 1, "value": 10000},
            {"time": 2, "value": 10200},
            {"time": 3, "value": 10120},
            {"time": 4, "value": 10170},
        ]
        m = calculate_metrics(trades, eq, 10000, 10170, 0.008)
        assert m["win_rate"] == pytest.approx(66.67, rel=0.01)
        assert m["profit_factor"] == pytest.approx(250.0 / 80.0, rel=0.01)
        assert m["max_drawdown"] == pytest.approx(0.8, rel=0.01)

    def test_no_trades(self):
        m = calculate_metrics([], [], 10000, 10000, 0.0)
        assert m["win_rate"] == 0.0
        assert m["total_return"] == 0.0
        assert m["profit_factor"] == 0.0
        assert m["sharpe_ratio"] == 0.0

    def test_all_losers(self):
        trades = [_make_trade(-100, "LOSS"), _make_trade(-50, "LOSS")]
        eq = [{"time": 1, "value": 10000}, {"time": 2, "value": 9900}, {"time": 3, "value": 9850}]
        m = calculate_metrics(trades, eq, 10000, 9850, 0.015)
        assert m["win_rate"] == 0.0
        assert m["profit_factor"] == 0.0
        assert m["total_return"] < 0

    def test_sharpe_near_zero_volatility(self):
        """When returns have near-zero std and positive mean, sharpe should be very large (>=100)."""
        values = [10000.0]
        for _ in range(4):
            values.append(values[-1] * 1.01)
        eq = [{"time": i, "value": v} for i, v in enumerate(values)]
        trades = [_make_trade(v * 0.01, "WIN") for v in values[:-1]]
        m = calculate_metrics(trades, eq, 10000, values[-1], 0.0)
        assert m["sharpe_ratio"] >= 100.0

    def test_works_with_pydantic_objects(self):
        """Metrics should handle objects with .pnl / .status attributes."""

        class FakeTrade:
            def __init__(self, pnl, status):
                self.pnl = pnl
                self.status = status

        trades = [FakeTrade(100, "WIN"), FakeTrade(-30, "LOSS")]
        eq = [{"time": 1, "value": 10000}, {"time": 2, "value": 10100}, {"time": 3, "value": 10070}]
        m = calculate_metrics(trades, eq, 10000, 10070, 0.003)
        assert m["win_rate"] == 50.0

    def test_sharpe_hourly_higher_than_daily(self):
        """1h timeframe should yield a higher Sharpe than 1d for the same trade returns."""
        trades = [_make_trade(50, "WIN"), _make_trade(50, "WIN"), _make_trade(-20, "LOSS")]
        eq = [
            {"time": 1, "value": 10000},
            {"time": 2, "value": 10050},
            {"time": 3, "value": 10100},
            {"time": 4, "value": 10080},
        ]
        # num_bars=2000 for both so the trade-density scaling is equal;
        # difference comes entirely from bars_per_year (1638 vs 252).
        m_1h = calculate_metrics(trades, eq, 10000, 10080, 0.0, timeframe="1h", num_bars=2000)
        m_1d = calculate_metrics(trades, eq, 10000, 10080, 0.0, timeframe="1d", num_bars=2000)
        assert m_1h["sharpe_ratio"] > m_1d["sharpe_ratio"]

    def test_sharpe_no_timeframe_defaults_to_252(self):
        """When timeframe=None, annualisation should equal sqrt(252) factor (legacy behaviour)."""
        trades = [_make_trade(100, "WIN"), _make_trade(-30, "LOSS"), _make_trade(80, "WIN")]
        eq = [
            {"time": 1, "value": 10000},
            {"time": 2, "value": 10100},
            {"time": 3, "value": 10070},
            {"time": 4, "value": 10150},
        ]
        # With num_bars=0 the annualisation falls back to 252 (n_returns/n_returns * 252 = 252).
        m_default = calculate_metrics(trades, eq, 10000, 10150, 0.0)
        m_daily = calculate_metrics(trades, eq, 10000, 10150, 0.0, timeframe="1d", num_bars=3)
        assert m_default["sharpe_ratio"] == pytest.approx(m_daily["sharpe_ratio"], rel=0.01)


# ──────────── downsample_equity_curve ────────────────


class TestDownsampleEquityCurve:
    def test_short_curve_unchanged(self):
        curve = [{"time": i, "value": 100 + i} for i in range(10)]
        assert downsample_equity_curve(curve, max_points=500) == curve

    def test_long_curve_downsampled(self):
        curve = [{"time": i, "value": 100 + i} for i in range(1000)]
        result = downsample_equity_curve(curve, max_points=100)
        assert len(result) == 100
        assert result[0] == curve[0]
        assert result[-1] == curve[-1]

    def test_exact_boundary(self):
        curve = [{"time": i, "value": 100} for i in range(500)]
        result = downsample_equity_curve(curve, max_points=500)
        assert len(result) == 500
