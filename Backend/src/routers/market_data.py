"""
src/routers/market_data.py
Market data retrieval endpoint.
"""

import logging
import time

from fastapi import APIRouter, HTTPException, Query

from src.core.data_provider import DataProvider
from src.core.dependencies import shared_data_provider

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/market-data/{symbol}/{timeframe}")
def get_market_data(
    symbol: str,
    timeframe: str,
    to: int | None = None,
    limit: int = Query(1000, ge=1, le=5000),
) -> list[dict] | dict:
    """
    Get market data for a symbol and timeframe.
    Symbol is automatically normalized to Polygon.io API format.
    Supports pagination via 'to' timestamp (seconds) and 'limit'.
    """
    request_start = time.perf_counter()
    try:
        if to is not None:
            df = shared_data_provider.fetch_historical_data(symbol, timeframe, to_timestamp=to, limit=limit)
        else:
            df = shared_data_provider.get_data_stale_first(symbol, timeframe)
            if df is not None and not df.empty and len(df) > limit:
                df = df.tail(limit)

        if df is None or df.empty:
            normalized = DataProvider.normalize_symbol(symbol)
            error_msg = f"No data found for symbol '{symbol}'"
            if normalized != symbol:
                error_msg += f" (normalized to '{normalized}')"
            error_msg += f" with timeframe '{timeframe}'. Please check the symbol format."
            logger.warning(error_msg)
            if to is None:
                raise HTTPException(status_code=404, detail=error_msg)
            else:
                return []

        df["time"] = df.index.astype("int64") // 10**9
        result = df.reset_index(drop=True).to_dict(orient="records")
        total_ms = (time.perf_counter() - request_start) * 1000
        logger.debug(
            "[MarketData] symbol=%s timeframe=%s to=%s limit=%s rows=%s ms=%.2f",
            symbol,
            timeframe,
            to,
            limit,
            len(result),
            total_ms,
        )
        return result
    except HTTPException:
        raise
    except Exception:
        logger.exception("Error fetching market data for %s/%s", symbol, timeframe)
        raise HTTPException(status_code=500, detail="Internal server error") from None
