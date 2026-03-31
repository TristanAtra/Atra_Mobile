"""
Regime-edge masking for multi-indicator entry signal generation.

When an entry rule includes a regime (level) condition, the raw per-bar boolean
mask would be true on every bar in-trend. We emit signals only on transitions
into satisfaction (including the first bar where the rule becomes true).
"""

from typing import Any

import numpy as np

# Phase 1 regime identifiers (current-bar level checks).
REGIME_EDGE_CONDITIONS: frozenset[str] = frozenset(
    {
        "ma_fast_above_slow",
        "ma_fast_below_slow",
        "ema_fast_above_slow",
        "ema_fast_below_slow",
        "macd_above_signal",
        "macd_below_signal",
    }
)


def entry_rule_contains_regime_condition(rule: dict[str, Any] | None) -> bool:
    """True if any condition in the rule is a regime (level) type."""
    if not rule:
        return False
    return any(
        cond.get("condition") in REGIME_EDGE_CONDITIONS for cond in (rule.get("conditions") or [])
    )


def regime_edge_mask(raw_mask: np.ndarray) -> np.ndarray:
    """
    True only where raw_mask transitions from False to True (bar 0 uses raw_mask[0]).

    Args:
        raw_mask: 1D boolean array aligned with bars.

    Returns:
        Boolean array of the same shape.
    """
    if raw_mask.size == 0:
        return raw_mask.copy()
    out = np.zeros_like(raw_mask, dtype=bool)
    out[0] = bool(raw_mask[0])
    if raw_mask.size > 1:
        prev = raw_mask[:-1]
        curr = raw_mask[1:]
        out[1:] = curr & (~prev)
    return out
