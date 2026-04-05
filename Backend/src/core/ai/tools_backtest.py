"""Backtesting tool implementations for the AI agent.

Contains legacy and multi-indicator backtest tools, the strategy optimiser
(``find_best_strategy``), Quick Start backtest, and supporting helpers such as
strategy templates, parameter grids, and default indicator parameters.
"""

from __future__ import annotations

import itertools
import logging
from typing import Any

from pydantic import ValidationError

from src.core.backtest_service import run_legacy_backtest, run_multi_indicator_backtest
from src.core.validation import VALID_TIMEFRAMES
from src.models.schemas import BacktestRequest, MultiIndicatorBacktestParams

logger = logging.getLogger(__name__)

_VALID_TIMEFRAMES = VALID_TIMEFRAMES
_VALID_STRATEGIES = frozenset({"ma_cross", "breakout", "rsi", "macd"})
_VALID_ASSET_CLASSES = frozenset({"forex", "stock", "crypto"})


def _validate_symbol(symbol: str) -> str:
    """Validate and normalize a trading symbol."""
    symbol = str(symbol).strip().upper()
    if not symbol or len(symbol) > 20:
        raise ValueError(f"Invalid symbol: {symbol!r}")
    return symbol


def _validate_timeframe(timeframe: str) -> str:
    """Validate timeframe is one of the supported values."""
    timeframe = str(timeframe).strip().lower()
    if timeframe not in _VALID_TIMEFRAMES:
        raise ValueError(f"Invalid timeframe {timeframe!r}. Must be one of: {', '.join(sorted(_VALID_TIMEFRAMES))}")
    return timeframe


# ---------------------------------------------------------------------------
# Indicator defaults and strategy templates
# ---------------------------------------------------------------------------

_DEFAULT_INDICATOR_PARAMS: dict[str, dict[str, Any]] = {
    "ma": {"fast_period": 20, "slow_period": 50},
    "ema": {"fast_period": 12, "slow_period": 26},
    "rsi": {"rsi_period": 14, "overbought": 70, "oversold": 30},
    "macd": {"fast_ema": 12, "slow_ema": 26, "signal_period": 9},
    "boll": {"period": 20, "std_dev": 2.0},
    "sr": {"sensitivity": 0.5},
    "atr": {"atr_period": 14},
    "donchian": {"period": 20},
    "williams": {"period": 14, "overbought": -20, "oversold": -80},
    "obv": {},
}


def _fill_default_params(indicators: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ensure each indicator has a params dict, filling defaults for missing ones."""
    for ind in indicators:
        if "params" not in ind or not ind["params"]:
            ind["params"] = dict(_DEFAULT_INDICATOR_PARAMS.get(ind.get("type", ""), {}))
    return indicators


# Strategy templates: indicator_type -> (long_condition, short_condition, rule_style)
# "regime" = always-in-market (exit on opposite signal)
# "threshold" = event-based (exit on opposite signal + TP/SL safety net)
_STRATEGY_TEMPLATES: dict[str, tuple[str, str, str]] = {
    "ma": ("ma_fast_above_slow", "ma_fast_below_slow", "regime"),
    "ema": ("ema_fast_above_slow", "ema_fast_below_slow", "regime"),
    "macd": ("macd_above_signal", "macd_below_signal", "regime"),
    "rsi": ("rsi_oversold", "rsi_overbought", "threshold"),
    "williams": ("williams_oversold", "williams_overbought", "threshold"),
    "boll": ("boll_touch_lower", "boll_touch_upper", "threshold"),
    "donchian": ("donchian_breakout_up", "donchian_breakout_down", "threshold"),
    "sr": ("sr_breakout_up", "sr_breakout_down", "threshold"),
    "atr": ("atr_rising", "atr_falling", "threshold"),
    "obv": ("obv_rising", "obv_falling", "threshold"),
}

# Parameter grids for sweep — kept small to stay under ~120 total combos.
_SWEEP_GRIDS: dict[str, dict[str, list[Any]]] = {
    "ma": {"fast_period": [10, 20, 30], "slow_period": [50, 100, 200]},
    "ema": {"fast_period": [8, 12, 21], "slow_period": [26, 50, 100]},
    "macd": {"fast_ema": [8, 12, 16], "slow_ema": [20, 26, 34], "signal_period": [7, 9, 12]},
    "rsi": {"rsi_period": [7, 14, 21], "overbought": [70, 75, 80], "oversold": [20, 25, 30]},
    "boll": {"period": [10, 20, 30], "std_dev": [1.5, 2.0, 2.5]},
    "donchian": {"period": [10, 20, 30, 50]},
    "williams": {"period": [7, 14, 21]},
    "sr": {"sensitivity": [0.3, 0.5, 0.7]},
    "atr": {"atr_period": [7, 14, 21]},
    "obv": {},
}


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------


def _count_by_status(trades: list[Any]) -> dict[str, int]:
    """Count trades by status (WIN/LOSS/BREAKEVEN)."""
    counts: dict[str, int] = {}
    for t in trades:
        status = t.status if hasattr(t, "status") else t.get("status", "UNKNOWN")
        counts[status] = counts.get(status, 0) + 1
    return counts


def _determine_better(
    metric: str,
    val_a: Any,
    val_b: Any,
    label_a: str,
    label_b: str,
) -> str:
    """Determine which result is better for a given metric."""
    if not isinstance(val_a, (int, float)) or not isinstance(val_b, (int, float)):
        return "N/A"

    higher_is_better = metric in ("win_rate", "total_return", "sharpe_ratio", "profit_factor", "total_trades")

    if val_a == val_b:
        return "tie"
    if higher_is_better:
        return label_a if val_a > val_b else label_b
    return label_a if val_a < val_b else label_b


def _build_and_run_template_backtest(
    symbol: str,
    timeframe: str,
    indicator_type: str,
    params: dict[str, Any],
    asset_class: str,
    initial_capital: float,
    lookback_bars: int,
) -> dict[str, Any]:
    """Build entry/exit rules from a strategy template and run a backtest.

    Shared helper used by both ``tool_find_best_strategy`` and
    ``tool_run_quick_start_backtest``.
    """
    long_cond, short_cond, rule_style = _STRATEGY_TEMPLATES[indicator_type]
    ind_id = f"tmpl-{indicator_type}"

    indicators = [{"id": ind_id, "type": indicator_type, "label": indicator_type.upper(), "params": params}]

    entry_rules: dict[str, Any] = {
        "long": {"conditions": [{"id": f"{ind_id}-el", "indicatorId": ind_id, "condition": long_cond}], "logic": "AND"},
        "short": {
            "conditions": [{"id": f"{ind_id}-es", "indicatorId": ind_id, "condition": short_cond}],
            "logic": "AND",
        },
    }

    exit_rules: dict[str, Any] = {
        "opposite_signal": True,
        "signal_exit_long": {
            "conditions": [{"id": f"{ind_id}-xl", "indicatorId": ind_id, "condition": short_cond}],
            "logic": "AND",
        },
        "signal_exit_short": {
            "conditions": [{"id": f"{ind_id}-xs", "indicatorId": ind_id, "condition": long_cond}],
            "logic": "AND",
        },
    }
    if rule_style == "threshold":
        exit_rules["tp"] = 3.0
        exit_rules["sl"] = 2.0

    req_data = {
        "symbol": symbol,
        "timeframe": timeframe,
        "asset_class": asset_class,
        "initial_capital": initial_capital,
        "indicators": indicators,
        "entry_rules": entry_rules,
        "exit_rules": exit_rules,
        "lookback_bars": lookback_bars,
    }
    validated = MultiIndicatorBacktestParams(**req_data)
    result = run_multi_indicator_backtest(validated.model_dump())

    return {
        "indicator_type": indicator_type,
        "rule_style": rule_style,
        "params_used": params,
        "total_trades": result.total_trades,
        "win_rate": result.win_rate,
        "total_return": result.total_return,
        "max_drawdown": result.max_drawdown,
        "sharpe_ratio": result.sharpe_ratio,
        "profit_factor": result.profit_factor,
        "trade_count_by_status": _count_by_status(result.trades),
        "_trades": [t.model_dump() for t in result.trades],
    }


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------


def tool_run_backtest(
    symbol: str,
    timeframe: str,
    strategy: str,
    params: dict[str, Any] | None = None,
    initial_balance: float = 10000.0,
    asset_class: str = "stock",
) -> dict[str, Any]:
    """Run a legacy single-strategy backtest and return results."""
    try:
        symbol = _validate_symbol(symbol)
        timeframe = _validate_timeframe(timeframe)
    except ValueError as exc:
        return {"error": str(exc)}

    strategy = str(strategy).strip().lower()
    if strategy not in _VALID_STRATEGIES:
        return {"error": f"Invalid strategy {strategy!r}. Must be one of: {', '.join(sorted(_VALID_STRATEGIES))}"}

    asset_class = str(asset_class).strip().lower()
    if asset_class not in _VALID_ASSET_CLASSES:
        asset_class = "stock"

    initial_balance = max(100.0, min(float(initial_balance), 10_000_000.0))

    params = params or {}
    try:
        request = BacktestRequest(
            symbol=symbol,
            timeframe=timeframe,
            strategy=strategy,
            initial_balance=initial_balance,
            asset_class=asset_class,
            params=params,
        )
        result = run_legacy_backtest(request)
        return {
            "total_trades": result.total_trades,
            "win_rate": result.win_rate,
            "total_return": result.total_return,
            "max_drawdown": result.max_drawdown,
            "sharpe_ratio": result.sharpe_ratio,
            "profit_factor": result.profit_factor,
            "trade_count_by_status": _count_by_status(result.trades),
            "_trades": [t.model_dump() for t in result.trades],
        }
    except Exception as exc:
        logger.warning("tool_run_backtest failed: %s", exc)
        return {"error": str(exc)}


def tool_run_multi_indicator_backtest(
    symbol: str,
    timeframe: str,
    asset_class: str,
    initial_capital: float,
    indicators: list[dict[str, Any]],
    entry_rules: dict[str, Any],
    exit_rules: dict[str, Any] | None = None,
    lookback_bars: int = 500,
) -> dict[str, Any]:
    """Run a multi-indicator backtest with custom entry/exit rules."""
    try:
        symbol = _validate_symbol(symbol)
        timeframe = _validate_timeframe(timeframe)
    except ValueError as exc:
        return {"error": str(exc)}

    asset_class = str(asset_class).strip().lower()
    if asset_class not in _VALID_ASSET_CLASSES:
        asset_class = "stock"

    initial_capital = max(100.0, min(float(initial_capital), 10_000_000.0))

    # LLM sometimes nests exit_rules/lookback_bars inside entry_rules
    if exit_rules is None and isinstance(entry_rules, dict) and "exit_rules" in entry_rules:
        exit_rules = entry_rules.pop("exit_rules")
    if isinstance(entry_rules, dict) and "lookback_bars" in entry_rules:
        lookback_bars = int(entry_rules.pop("lookback_bars"))
    if exit_rules is None:
        exit_rules = {"tp": 2.0, "sl": 1.0, "opposite_signal": False}

    lookback_bars = max(100, min(int(lookback_bars), 50_000))

    if not indicators:
        return {"error": "At least one indicator is required."}

    indicators = _fill_default_params(indicators)

    try:
        req_data = {
            "symbol": symbol,
            "timeframe": timeframe,
            "asset_class": asset_class,
            "initial_capital": initial_capital,
            "indicators": indicators,
            "entry_rules": entry_rules,
            "exit_rules": exit_rules,
            "lookback_bars": lookback_bars,
        }
        validated = MultiIndicatorBacktestParams(**req_data)
        result = run_multi_indicator_backtest(validated.model_dump())
        return {
            "total_trades": result.total_trades,
            "win_rate": result.win_rate,
            "total_return": result.total_return,
            "max_drawdown": result.max_drawdown,
            "sharpe_ratio": result.sharpe_ratio,
            "profit_factor": result.profit_factor,
            "trade_count_by_status": _count_by_status(result.trades),
            "_trades": [t.model_dump() for t in result.trades],
        }
    except ValidationError as exc:
        logger.warning("tool_run_multi_indicator_backtest validation failed: %s", exc)
        return {"error": "Invalid multi-indicator backtest parameters."}
    except Exception as exc:
        logger.warning("tool_run_multi_indicator_backtest failed: %s", exc)
        return {"error": str(exc)}


def tool_run_quick_start_backtest(
    symbol: str,
    timeframe: str,
    indicator_type: str,
    params: dict[str, Any] | None = None,
    asset_class: str = "stock",
    initial_capital: float = 10000.0,
    lookback_bars: int = 500,
) -> dict[str, Any]:
    """Run a backtest using proven regime-based Quick Start rules for a single indicator."""
    try:
        symbol = _validate_symbol(symbol)
        timeframe = _validate_timeframe(timeframe)
    except ValueError as exc:
        return {"error": str(exc)}

    indicator_type = str(indicator_type).strip().lower()
    if indicator_type not in _STRATEGY_TEMPLATES:
        supported = ", ".join(sorted(_STRATEGY_TEMPLATES))
        return {"error": f"Unsupported indicator type {indicator_type!r}. Supported: {supported}"}

    asset_class = str(asset_class).strip().lower()
    if asset_class not in _VALID_ASSET_CLASSES:
        asset_class = "stock"

    initial_capital = max(100.0, min(float(initial_capital), 10_000_000.0))
    lookback_bars = max(100, min(int(lookback_bars), 50_000))

    merged_params = dict(_DEFAULT_INDICATOR_PARAMS.get(indicator_type, {}))
    if params:
        merged_params.update(params)

    try:
        return _build_and_run_template_backtest(
            symbol, timeframe, indicator_type, merged_params, asset_class, initial_capital, lookback_bars
        )
    except ValidationError as exc:
        logger.warning("tool_run_quick_start_backtest validation failed: %s", exc)
        return {"error": "Invalid backtest parameters."}
    except Exception as exc:
        logger.warning("tool_run_quick_start_backtest failed for %s %s: %s", symbol, timeframe, exc)
        return {"error": str(exc)}


def tool_find_best_strategy(
    symbol: str,
    timeframe: str,
    asset_class: str = "stock",
    initial_capital: float = 10000.0,
    lookback_bars: int = 500,
    optimize_for: str = "sharpe_ratio",
    indicator_types: list[str] | None = None,
) -> dict[str, Any]:
    """Sweep all indicator types with preset parameter grids and return the top 5 strategies."""
    try:
        symbol = _validate_symbol(symbol)
        timeframe = _validate_timeframe(timeframe)
    except ValueError as exc:
        return {"error": str(exc)}

    valid_metrics = ("sharpe_ratio", "total_return", "win_rate", "profit_factor")
    optimize_for = str(optimize_for).strip().lower()
    if optimize_for not in valid_metrics:
        return {"error": f"Invalid optimize_for {optimize_for!r}. Must be one of: {', '.join(valid_metrics)}"}

    asset_class = str(asset_class).strip().lower()
    if asset_class not in _VALID_ASSET_CLASSES:
        asset_class = "stock"

    initial_capital = max(100.0, min(float(initial_capital), 10_000_000.0))
    lookback_bars = max(100, min(int(lookback_bars), 50_000))

    types_to_test = list(_STRATEGY_TEMPLATES.keys())
    if indicator_types:
        types_to_test = [t.strip().lower() for t in indicator_types if t.strip().lower() in _STRATEGY_TEMPLATES]
        if not types_to_test:
            return {"error": f"No valid indicator types provided. Supported: {', '.join(sorted(_STRATEGY_TEMPLATES))}"}

    all_results: list[dict[str, Any]] = []
    errors: list[str] = []

    for ind_type in types_to_test:
        grid = _SWEEP_GRIDS.get(ind_type, {})
        defaults = dict(_DEFAULT_INDICATOR_PARAMS.get(ind_type, {}))

        if not grid:
            # No params to sweep — run with defaults only
            try:
                res = _build_and_run_template_backtest(
                    symbol, timeframe, ind_type, defaults, asset_class, initial_capital, lookback_bars
                )
                if "error" not in res:
                    all_results.append(res)
                else:
                    errors.append(f"{ind_type}: {res['error']}")
            except Exception as exc:
                errors.append(f"{ind_type}: {exc}")
            continue

        param_names = list(grid.keys())
        param_values = list(grid.values())

        for combo in itertools.product(*param_values):
            params = dict(defaults)
            params.update(dict(zip(param_names, combo)))

            try:
                res = _build_and_run_template_backtest(
                    symbol, timeframe, ind_type, params, asset_class, initial_capital, lookback_bars
                )
                if "error" not in res:
                    all_results.append(res)
                else:
                    errors.append(f"{ind_type}({params}): {res['error']}")
            except Exception as exc:
                errors.append(f"{ind_type}({params}): {exc}")

    if not all_results:
        return {"error": f"All strategy combinations failed. First errors: {'; '.join(errors[:3])}"}

    all_results.sort(key=lambda r: r.get(optimize_for, 0), reverse=True)
    top_5 = all_results[:5]

    # Strip _trades from non-top results to keep response small
    best_trades = top_5[0].pop("_trades", [])
    for r in top_5[1:]:
        r.pop("_trades", None)

    # Add rank
    for i, r in enumerate(top_5):
        r["rank"] = i + 1

    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "optimize_for": optimize_for,
        "total_strategies_tested": len(all_results) + len(errors),
        "successful_tests": len(all_results),
        "top_5": top_5,
        # Flatten top-1 metrics to top level for executor _is_backtest_result() detection
        "total_trades": top_5[0]["total_trades"],
        "win_rate": top_5[0]["win_rate"],
        "total_return": top_5[0]["total_return"],
        "max_drawdown": top_5[0]["max_drawdown"],
        "sharpe_ratio": top_5[0]["sharpe_ratio"],
        "profit_factor": top_5[0]["profit_factor"],
        "_trades": best_trades,
    }
