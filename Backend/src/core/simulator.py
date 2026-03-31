"""
src/core/simulator.py
Shared helpers for backtest simulation: status normalization, metrics, downsampling.
Extracted from the duplicated code in api.py run_legacy_backtest / run_multi_indicator_backtest.
"""

import numpy as np


def normalize_status(status: str, price_diff_raw: float) -> str:
    """
    Convert intermediate statuses (OPEN, SIGNAL_EXIT) into final
    WIN / LOSS / BREAKEVEN based on the raw price difference.

    Args:
        status: Current trade status.
        price_diff_raw: (exit - entry) for longs, (entry - exit) for shorts.

    Returns:
        Normalized status string.
    """
    if status in ("OPEN", "SIGNAL_EXIT"):
        if price_diff_raw > 0:
            return "WIN"
        elif price_diff_raw < 0:
            return "LOSS"
        else:
            return "BREAKEVEN"
    return status


def calculate_metrics(
    trades: list,
    equity_curve: list[dict[str, float]],
    initial_capital: float,
    final_balance: float,
    max_drawdown: float,
) -> dict:
    """
    Compute aggregate performance metrics from a list of completed trades.

    Strategy Lab uses a discrete trade loop (entries on signals, equity stepped at
    trade exits). Total return, Sharpe (from the downsampled equity curve), and
    related fields therefore differ from a fully vectorized or continuous
    mark-to-every-bar backtest that applies the same indicator logic.

    Args:
        trades: List of trade objects/dicts that have ``.pnl`` and ``.status`` attributes.
        equity_curve: List of {"time": int, "value": float} dicts.
        initial_capital: Starting capital.
        final_balance: Ending balance after all trades.
        max_drawdown: Maximum drawdown as a fraction (0-1).

    Returns:
        Dict with keys: win_rate, total_return, profit_factor, sharpe_ratio,
        max_drawdown (as percentage 0-100).
    """
    total = len(trades)

    # Win rate
    win_count = sum(1 for t in trades if _get_attr(t, "status") == "WIN")
    win_rate = (win_count / total * 100) if total > 0 else 0

    # Total return
    total_return = ((final_balance - initial_capital) / initial_capital) * 100 if initial_capital > 0 else 0

    # Profit factor
    gross_profit = sum(_get_attr(t, "pnl") for t in trades if _get_attr(t, "pnl") > 0)
    gross_loss = abs(sum(_get_attr(t, "pnl") for t in trades if _get_attr(t, "pnl") < 0))
    if gross_loss > 0:
        profit_factor = gross_profit / gross_loss
    elif gross_profit > 0:
        profit_factor = gross_profit  # All winning trades
    else:
        profit_factor = 0.0

    # Sharpe ratio (annualized from equity curve returns)
    sharpe_ratio = 0.0
    if len(equity_curve) > 1:
        returns = []
        for i in range(1, len(equity_curve)):
            prev_value = equity_curve[i - 1]["value"]
            curr_value = equity_curve[i]["value"]
            if prev_value > 0:
                returns.append((curr_value - prev_value) / prev_value)

        if returns:
            mean_ret = np.mean(returns)
            std_ret = np.std(returns)
            if std_ret > 0:
                sharpe_ratio = mean_ret / std_ret * np.sqrt(252)
            elif mean_ret > 0:
                sharpe_ratio = 100.0

    return {
        "win_rate": round(win_rate, 2),
        "total_return": round(total_return, 2),
        "profit_factor": round(profit_factor, 2),
        "sharpe_ratio": round(sharpe_ratio, 2),
        "max_drawdown": round(max_drawdown * 100, 2),
    }


def downsample_equity_curve(equity_curve: list[dict[str, float]], max_points: int = 500) -> list[dict[str, float]]:
    """
    Downsample an equity curve to at most *max_points* entries for lighter API payloads.
    """
    if len(equity_curve) <= max_points:
        return equity_curve
    indices = np.linspace(0, len(equity_curve) - 1, max_points, dtype=int)
    return [equity_curve[i] for i in indices]


# ── internal helper ──


def _get_attr(obj, name):
    """Retrieve an attribute from either a Pydantic model or a plain dict."""
    if isinstance(obj, dict):
        return obj.get(name, 0)
    return getattr(obj, name, 0)
