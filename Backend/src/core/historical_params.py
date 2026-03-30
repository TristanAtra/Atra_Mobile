"""
src/core/historical_params.py
Read historically-tested best strategy parameters from Supabase.
"""

from __future__ import annotations

import logging
from typing import Any

from postgrest.exceptions import APIError

logger = logging.getLogger(__name__)

TABLE_NAME = "historical_strategy_parameters"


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
    Return all rows from historical_strategy_parameters whose ticker matches
    symbol_timeframe_% using a single LIKE on ticker. Literal underscores between
    segments are escaped so they are not treated as single-char wildcards.

    Returns an empty list when no rows match. On Supabase/PostgREST errors, logs
    and re-raises APIError.
    """
    sym = (symbol or "").strip()
    tf = (timeframe or "").strip()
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
