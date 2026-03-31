"""
Snapshot / regression tests for the full backtesting pipeline.

Uses deterministic (seeded) OHLCV data so that signal generation and
simulation produce identical results on every run.  On the first run each
snapshot file is created and the test is skipped.  On subsequent runs the
output is compared byte-for-byte against the snapshot.  If an intentional
change alters the output, delete the corresponding snapshot file and re-run.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.core.indicators import calculate_macd, calculate_rsi, calculate_sma
from src.core.pnl import calculate_position_size, calculate_trade_pnl
from src.core.simulator import calculate_metrics, normalize_status
from src.strategies.ma_cross import generate_ma_signals
from src.strategies.multi_indicator import (
    MultiIndicatorEngine,
    generate_multi_indicator_signals,
)

SNAPSHOT_DIR = Path(__file__).parent / "snapshots"


# ─────────────── Deterministic data builders ───────────────


def create_deterministic_ohlcv(seed: int = 42, n_bars: int = 200) -> pd.DataFrame:
    """Generate reproducible OHLCV data using a fixed random seed."""
    rng = np.random.RandomState(seed)
    close = 100.0 + np.cumsum(rng.randn(n_bars) * 0.5)
    high = close + rng.uniform(0.1, 1.0, n_bars)
    low = close - rng.uniform(0.1, 1.0, n_bars)
    open_ = close + rng.randn(n_bars) * 0.3
    volume = rng.randint(1000, 10000, n_bars).astype(float)
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=pd.date_range("2024-01-01", periods=n_bars, freq="D"),
    )


def _snapshot_path(name: str) -> Path:
    return SNAPSHOT_DIR / f"{name}.json"


def _to_json_safe(obj):
    """Convert numpy types to native Python types for consistent JSON serialization."""
    if isinstance(obj, dict):
        return {k: _to_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_to_json_safe(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    return obj


def _compare_or_create(name: str, current_data: list | dict):
    """Compare current output against saved snapshot, or create snapshot on first run."""
    path = _snapshot_path(name)
    current_data = _to_json_safe(current_data)
    current_json = json.dumps(current_data, indent=2)

    if not path.exists():
        SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(current_json, encoding="utf-8")
        pytest.skip(f"Snapshot '{name}' created. Re-run to validate.")

    expected = json.loads(path.read_text(encoding="utf-8"))
    assert current_data == expected, (
        f"Regression: '{name}' output differs from snapshot.\nIf intentional, delete {path} and re-run to update."
    )


# ──────────── Simulation helper (mirrors api.py logic) ─────────


def _simulate_trades(df, signals, tp_pct, sl_pct, initial_capital, asset_class, symbol):
    """
    Minimal simulation loop matching the core logic of api.py run_multi_indicator_backtest.
    Extracts only what's needed for deterministic regression testing.
    """
    balance = initial_capital
    trades = []
    equity_curve = []
    peak_balance = balance
    max_drawdown = 0.0
    last_exit_idx = -1

    for sig in signals:
        bar_idx = sig["bar_idx"]
        if bar_idx <= last_exit_idx:
            continue

        entry_price = sig["price"]
        direction = sig["type"]

        if direction == "LONG":
            tp_price = entry_price * (1 + tp_pct) if tp_pct is not None else None
            sl_price = entry_price * (1 - sl_pct) if sl_pct is not None else None
        else:
            tp_price = entry_price * (1 - tp_pct) if tp_pct is not None else None
            sl_price = entry_price * (1 + sl_pct) if sl_pct is not None else None

        # Scan future bars for TP/SL
        exit_price = entry_price
        exit_idx = bar_idx
        status = "OPEN"

        for i in range(bar_idx + 1, len(df)):
            row = df.iloc[i]
            if direction == "LONG":
                if sl_price is not None and row["low"] <= sl_price:
                    exit_price, exit_idx, status = sl_price, i, "LOSS"
                    break
                if tp_price is not None and row["high"] >= tp_price:
                    exit_price, exit_idx, status = tp_price, i, "WIN"
                    break
            else:
                if sl_price is not None and row["high"] >= sl_price:
                    exit_price, exit_idx, status = sl_price, i, "LOSS"
                    break
                if tp_price is not None and row["low"] <= tp_price:
                    exit_price, exit_idx, status = tp_price, i, "WIN"
                    break
            exit_price = row["close"]
            exit_idx = i

        last_exit_idx = exit_idx

        price_diff = (exit_price - entry_price) if direction == "LONG" else (entry_price - exit_price)
        status = normalize_status(status, price_diff)

        lot_size, units = calculate_position_size(balance, entry_price, symbol, asset_class)
        pnl = calculate_trade_pnl(
            price_diff, symbol, asset_class, entry_price, exit_price, lot_size=lot_size, units=units
        )
        balance += pnl
        peak_balance = max(peak_balance, balance)
        dd = (peak_balance - balance) / peak_balance if peak_balance > 0 else 0
        max_drawdown = max(max_drawdown, dd)

        trades.append(
            {
                "bar_idx": bar_idx,
                "exit_idx": exit_idx,
                "type": direction,
                "entry_price": round(entry_price, 6),
                "exit_price": round(exit_price, 6),
                "pnl": round(pnl, 4),
                "status": status,
            }
        )
        equity_curve.append({"idx": exit_idx, "value": round(balance, 4)})

    metrics = calculate_metrics(
        trades,
        [{"time": e["idx"], "value": e["value"]} for e in equity_curve],
        initial_capital,
        balance,
        max_drawdown,
    )
    return trades, metrics


# ───────────────── Regression: MA cross signals ────────────────


class TestMACrossRegression:
    def test_signal_count_stable(self):
        df = create_deterministic_ohlcv(seed=42, n_bars=200)
        signals = generate_ma_signals(df, {"fast_period": 10, "slow_period": 30})
        current = [
            {"bar_idx": df.index.get_loc(s["time"]), "type": s["type"], "price": round(s["price"], 6)} for s in signals
        ]
        _compare_or_create("ma_cross_signals_seed42", current)

    def test_full_backtest_stable(self):
        df = create_deterministic_ohlcv(seed=42, n_bars=200)
        signals = generate_ma_signals(df, {"fast_period": 10, "slow_period": 30})
        signals_with_idx = [
            {"bar_idx": df.index.get_loc(s["time"]), "type": s["type"], "price": s["price"]} for s in signals
        ]
        trades, metrics = _simulate_trades(
            df,
            signals_with_idx,
            tp_pct=0.02,
            sl_pct=0.01,
            initial_capital=10_000,
            asset_class="stock",
            symbol="TEST",
        )
        _compare_or_create("ma_cross_backtest_seed42", {"trades": trades, "metrics": metrics})


# ───────────── Regression: Multi-indicator signals ─────────────


class TestMultiIndicatorRegression:
    def _run_signals(self, seed=42):
        df = create_deterministic_ohlcv(seed=seed, n_bars=200)
        indicators = [
            {"id": "ma1", "type": "ma", "params": {"fast_period": 10, "slow_period": 30}},
            {"id": "rsi1", "type": "rsi", "params": {"rsi_period": 14, "oversold": 30, "overbought": 70}},
        ]
        entry_rules = {
            "long": {
                "logic": "AND",
                "conditions": [{"condition": "ma_cross_up", "indicatorId": "ma1"}],
            },
            "short": {
                "logic": "AND",
                "conditions": [{"condition": "ma_cross_down", "indicatorId": "ma1"}],
            },
        }
        signals = generate_multi_indicator_signals(df, indicators, entry_rules)
        return df, signals

    def test_signal_output_stable(self):
        df, signals = self._run_signals(seed=42)
        current = [{"bar_idx": s["bar_idx"], "type": s["type"], "price": round(s["price"], 6)} for s in signals]
        _compare_or_create("multi_indicator_signals_seed42", current)

    def test_full_backtest_stable(self):
        df, signals = self._run_signals(seed=42)
        trades, metrics = _simulate_trades(
            df,
            signals,
            tp_pct=0.03,
            sl_pct=0.015,
            initial_capital=10_000,
            asset_class="forex",
            symbol="EURUSD",
        )
        _compare_or_create("multi_indicator_backtest_seed42", {"trades": trades, "metrics": metrics})

    def test_and_logic_signals_stable(self):
        """MA + RSI combined with AND logic."""
        df = create_deterministic_ohlcv(seed=99, n_bars=300)
        indicators = [
            {"id": "ma1", "type": "ma", "params": {"fast_period": 10, "slow_period": 30}},
            {"id": "rsi1", "type": "rsi", "params": {"rsi_period": 14, "oversold": 30, "overbought": 70}},
        ]
        entry_rules = {
            "long": {
                "logic": "AND",
                "conditions": [
                    {"condition": "ma_cross_up", "indicatorId": "ma1"},
                    {"condition": "rsi_oversold", "indicatorId": "rsi1"},
                ],
            },
            "short": {
                "logic": "AND",
                "conditions": [
                    {"condition": "ma_cross_down", "indicatorId": "ma1"},
                    {"condition": "rsi_overbought", "indicatorId": "rsi1"},
                ],
            },
        }
        signals = generate_multi_indicator_signals(df, indicators, entry_rules)
        current = [{"bar_idx": s["bar_idx"], "type": s["type"], "price": round(s["price"], 6)} for s in signals]
        _compare_or_create("multi_indicator_and_logic_seed99", current)


class TestCrossVsRegimeSignalCounts:
    """Regime-edge: raw per-bar regime mask can be true for many bars; emitted longs stay sparse."""

    def test_regime_long_edges_less_than_raw_regime_mask(self):
        df = create_deterministic_ohlcv(seed=42, n_bars=200)
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 10, "slow_period": 30}}]
        regime_rules = {
            "long": {"logic": "AND", "conditions": [{"condition": "ma_fast_above_slow", "indicatorId": "ma1"}]},
            "short": {},
        }
        engine = MultiIndicatorEngine(df, indicators)
        raw_true = int(engine.evaluate_rule_series(regime_rules["long"]).sum())
        regime_signals = generate_multi_indicator_signals(df, indicators, regime_rules, engine=engine)
        n_long = sum(1 for s in regime_signals if s["type"] == "LONG")
        assert raw_true >= n_long
        if raw_true > 1:
            assert n_long < raw_true

    def test_monotonic_uptrend_one_regime_long_many_in_trend_bars(self):
        """Long uptrend: fast > slow for many bars after warmup; edge emits one long, raw mask many Trues."""
        n = 120
        prices = [100.0 + i * 0.2 for i in range(n)]
        close = np.array(prices, dtype=float)
        df = pd.DataFrame(
            {
                "open": close + 0.1,
                "high": close + 0.5,
                "low": close - 0.5,
                "close": close,
                "volume": [1000.0] * n,
            },
            index=pd.date_range("2024-01-01", periods=n, freq="D"),
        )
        indicators = [{"id": "ma1", "type": "ma", "params": {"fast_period": 5, "slow_period": 15}}]
        regime_rules = {
            "long": {"logic": "AND", "conditions": [{"condition": "ma_fast_above_slow", "indicatorId": "ma1"}]},
            "short": {},
        }
        engine = MultiIndicatorEngine(df, indicators)
        raw_true = int(engine.evaluate_rule_series(regime_rules["long"]).sum())
        regime_signals = generate_multi_indicator_signals(df, indicators, regime_rules, engine=engine)
        n_long = sum(1 for s in regime_signals if s["type"] == "LONG")
        assert raw_true > 20
        assert n_long == 1


# ────────────── Regression: Indicator values ───────────────────


class TestIndicatorValueRegression:
    def test_sma_values_stable(self):
        df = create_deterministic_ohlcv(seed=42, n_bars=50)
        sma = calculate_sma(df["close"], 10)
        current = [round(v, 8) if not np.isnan(v) else None for v in sma.values]
        _compare_or_create("sma_10_seed42", current)

    def test_rsi_values_stable(self):
        df = create_deterministic_ohlcv(seed=42, n_bars=50)
        rsi = calculate_rsi(df["close"], 14)
        current = [round(v, 8) if not np.isnan(v) else None for v in rsi.values]
        _compare_or_create("rsi_14_seed42", current)

    def test_macd_values_stable(self):
        df = create_deterministic_ohlcv(seed=42, n_bars=50)
        macd_line, signal_line, histogram = calculate_macd(df["close"])
        current = {
            "macd": [round(v, 8) for v in macd_line.values],
            "signal": [round(v, 8) for v in signal_line.values],
            "histogram": [round(v, 8) for v in histogram.values],
        }
        _compare_or_create("macd_default_seed42", current)


# ──────────── Regression: P&L consistency ──────────────────────


class TestPnLRegression:
    def test_forex_pnl_stable(self):
        """A fixed set of trades through the P&L pipeline should produce identical results."""
        scenarios = []
        for symbol, entry, exit_, diff in [
            ("EURUSD", 1.1000, 1.1050, 0.0050),
            ("USDJPY", 150.00, 150.50, 0.50),
            ("EURJPY", 160.00, 161.00, 1.00),
            ("EURGBP", 0.8500, 0.8520, 0.0020),
        ]:
            lot_size, units = calculate_position_size(10_000, entry, symbol, "forex")
            pnl = calculate_trade_pnl(diff, symbol, "forex", entry, exit_, lot_size=lot_size, units=units)
            scenarios.append(
                {
                    "symbol": symbol,
                    "lot_size": round(lot_size, 8),
                    "units": units,
                    "pnl": round(pnl, 6),
                }
            )
        _compare_or_create("forex_pnl_scenarios", scenarios)
