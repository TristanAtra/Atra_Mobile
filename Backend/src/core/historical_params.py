"""
src/core/historical_params.py
Read historically-tested best strategy parameters from Supabase.
"""

from __future__ import annotations

import logging
from typing import Any

from postgrest.exceptions import APIError

logger = logging.getLogger(__name__)

TABLE_NAME = "optimal_strategies"

# Chart/UI timeframe codes (e.g. 1h, 5m) vs keys embedded in optimal_strategies.ticker
# (e.g. AAPL_1hour_MA). The pipeline stores long-form names; the app sends short codes.
_CHART_TF_TO_TICKER_TF: dict[str, str] = {
    "1m": "1min",
    "5m": "5min",
    "15m": "15min",
    "30m": "30min",
    "1h": "1hour",
    "4h": "4hour",
    "1d": "1day",
    "1w": "1week",
}


def normalize_timeframe_for_optimal_strategies(timeframe: str) -> str:
    """
    Map UI/chart timeframe strings to the segment used in optimal_strategies.ticker.

    Unknown values are returned stripped so callers already using DB-style names
    (e.g. ``1hour``) pass through unchanged.
    """
    raw = (timeframe or "").strip()
    if not raw:
        return raw
    key = raw.lower()
    return _CHART_TF_TO_TICKER_TF.get(key, raw)


def _escape_like_fragment(value: str) -> str:
    """Escape SQL LIKE metacharacters (PostgreSQL default escape is backslash)."""
    return (
        value.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )


def fetch_historical_strategy_parameters(
    symbol: str,
    timeframe: str,
    client: Any,
) -> list[dict[str, Any]]:
    """
    Return all rows from optimal_strategies whose ticker matches
    symbol_timeframe_% using a single LIKE on ticker. Literal underscores between
    segments are escaped so they are not treated as single-char wildcards.

    ``timeframe`` is normalized from chart codes (e.g. ``1h``) to DB ticker keys
    (e.g. ``1hour``) before matching.

    Returns an empty list when no rows match. On Supabase/PostgREST errors, logs
    and re-raises APIError.
    """
    sym = (symbol or "").strip()
    tf = normalize_timeframe_for_optimal_strategies(timeframe)
    # Use \_ between parts so "AAPL_1hour_MA" matches prefix AAPL_1hour_, not AAPL<any>1<any>...
    pattern = f"{_escape_like_fragment(sym)}\\_{_escape_like_fragment(tf)}\\_%"

    try:
        result = (
            client.table(TABLE_NAME)
            .select("*")
            .like("ticker", pattern)
            .execute()
        )
    except APIError as exc:
        logger.warning(
            "Supabase query failed for historical strategy parameters (symbol=%s, timeframe=%s): %s",
            sym,
            tf,
            exc,
        )
        raise

    rows = result.data
    if rows is None:
        return []
    if not rows:
        return []
    if not isinstance(rows, list):
        logger.warning(
            "Unexpected Supabase response type for historical params: %s",
            type(rows).__name__,
        )
        return []

    return rows
