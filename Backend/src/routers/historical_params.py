"""
src/routers/historical_params.py
GET /historical-params/{symbol}/{timeframe} — best backtested strategy params per ticker key.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException
from postgrest.exceptions import APIError
from pydantic import BaseModel, Field

from config import settings
from src.core.historical_params import fetch_historical_strategy_parameters

logger = logging.getLogger(__name__)

router = APIRouter()


def _init_supabase_client() -> Any | None:
    """Initialize the module-level Supabase client using service role key."""
    url = getattr(settings, "SUPABASE_URL", "") or ""
    key = getattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "") or ""
    if not url or not key:
        return None
    try:
        from supabase import create_client

        return create_client(url, key)
    except (ImportError, OSError, ValueError, TypeError) as exc:
        logger.warning("Supabase client unavailable for historical params: %s", exc)
        return None


_supabase_client: Any | None = _init_supabase_client()


class HistoricalStrategyParameterRecord(BaseModel):
    """One row from ``historical_strategy_parameters``."""

    ticker: str
    best_strategy: str
    total_return: float
    sharpe_ratio: float
    max_drawdown: float
    parameters: dict[str, Any] = Field(default_factory=dict)
    last_updated: datetime
    timeframe: str
    bars_tested: int
    data_start: datetime
    data_end: datetime


def _row_to_record(row: dict[str, Any]) -> HistoricalStrategyParameterRecord:
    params = row.get("parameters")
    if not isinstance(params, dict):
        params = {}
    return HistoricalStrategyParameterRecord(
        ticker=row["ticker"],
        best_strategy=row["best_strategy"],
        total_return=float(row["total_return"]),
        sharpe_ratio=float(row["sharpe_ratio"]),
        max_drawdown=float(row["max_drawdown"]),
        parameters=params,
        last_updated=row["last_updated"],
        timeframe=row["timeframe"],
        bars_tested=int(row["bars_tested"]),
        data_start=row["data_start"],
        data_end=row["data_end"],
    )


@router.get(
    "/historical-params/{symbol}/{timeframe}",
    response_model=list[HistoricalStrategyParameterRecord],
)
def get_historical_strategy_parameters(symbol: str, timeframe: str) -> list[HistoricalStrategyParameterRecord]:
    """Return all stored best-parameter rows for ``symbol`` and ``timeframe`` (via ``ticker`` prefix)."""
    client = _supabase_client
    if client is None:
        raise HTTPException(status_code=503, detail="Historical parameters service unavailable")

    try:
        rows = fetch_historical_strategy_parameters(symbol, timeframe, client)
    except APIError as exc:
        logger.exception(
            "Failed to load historical strategy parameters for %s %s: %s",
            symbol,
            timeframe,
            exc,
        )
        raise HTTPException(
            status_code=500,
            detail="Failed to load historical strategy parameters",
        ) from exc

    return [_row_to_record(r) for r in rows]
