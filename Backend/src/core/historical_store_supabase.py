"""
src/core/historical_store_supabase.py
Supabase-backed persistent store for OHLCV bars (replaces Parquet files).
Uses table ohlcv_bars and optional RPC get_ohlcv_stats.
Works in both development and production; requires SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.
"""

import logging
from datetime import UTC, datetime
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)

TABLE_NAME = "ohlcv_bars"
CANONICAL_TIMEFRAMES = ("1m", "5m", "15m", "30m", "1h", "4h", "1d", "1w")
OHLCV_COLUMNS = ["open", "high", "low", "close", "volume"]
# Max bars for initial chart load (read). Kept small because the frontend lazy-loads older bars on scroll.
INITIAL_LOAD_LIMIT = 1000
# Max bars for range queries (read_range) used by indicators, backtest, and swing levels.
RANGE_QUERY_LIMIT = 5000


def _get_client():
    """Lazy Supabase client from config. Returns None if URL/key missing (dev or prod)."""
    try:
        from config import settings
    except ImportError:
        logger.debug("config.settings not available for Supabase store")
        return None
    url = (getattr(settings, "SUPABASE_URL", "") or "").strip()
    key = (getattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "") or "").strip()
    if not url or not key:
        return None
    try:
        from supabase import create_client

        return create_client(url, key)
    except Exception as e:
        logger.warning("Supabase client init failed for historical store: %s", e)
        return None


_client: Any | None = None


def _client_once():
    global _client
    if _client is None:
        _client = _get_client()
    return _client


def read(symbol: str, timeframe: str) -> pd.DataFrame | None:
    """
    Load the most recent bars for (symbol, timeframe). Returns DataFrame with timestamp index
    and OHLCV columns sorted ascending (oldest → newest).
    Returns None if store unavailable or on error.
    """
    client = _client_once()
    if not client:
        return None
    try:
        # Fetch newest bars first (desc), then reverse to ascending for the caller.
        # This ensures the initial chart load shows the most recent data, not the oldest.
        r = (
            client.table(TABLE_NAME)
            .select("ts,open,high,low,close,volume")
            .eq("symbol", symbol)
            .eq("timeframe", timeframe)
            .order("ts", desc=True)
            .limit(INITIAL_LOAD_LIMIT)
            .execute()
        )
    except Exception as e:
        logger.warning("Supabase read failed for %s %s: %s", symbol, timeframe, e)
        return None
    if not r.data or len(r.data) == 0:
        return None
    df = pd.DataFrame(r.data)
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    df.set_index("ts", inplace=True)
    df.index.name = None
    df = df[OHLCV_COLUMNS].astype(float).sort_index()
    return df


def read_range(
    symbol: str,
    timeframe: str,
    from_ts: int,
    to_ts: int,
) -> pd.DataFrame:
    """
    Load bars in [from_ts, to_ts] (unix seconds). Returns DataFrame with timestamp index and OHLCV columns.
    Returns empty DataFrame if store unavailable or on error.
    """
    client = _client_once()
    if not client:
        return pd.DataFrame(columns=OHLCV_COLUMNS)
    from_dt = datetime.fromtimestamp(from_ts, tz=UTC).isoformat()
    to_dt = datetime.fromtimestamp(to_ts, tz=UTC).isoformat()
    try:
        r = (
            client.table(TABLE_NAME)
            .select("ts,open,high,low,close,volume")
            .eq("symbol", symbol)
            .eq("timeframe", timeframe)
            .gte("ts", from_dt)
            .lte("ts", to_dt)
            .order("ts")
            .limit(RANGE_QUERY_LIMIT)
            .execute()
        )
    except Exception as e:
        logger.warning("Supabase read_range failed for %s %s: %s", symbol, timeframe, e)
        return pd.DataFrame(columns=OHLCV_COLUMNS)
    if not r.data:
        return pd.DataFrame(columns=OHLCV_COLUMNS)
    df = pd.DataFrame(r.data)
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    df.set_index("ts", inplace=True)
    df.index.name = None
    return df[OHLCV_COLUMNS].astype(float)


def read_tail(symbol: str, timeframe: str, to_ts: int, limit: int) -> pd.DataFrame:
    """
    Load up to `limit` bars with ts <= to_ts, newest first then reversed to ascending.
    Returns DataFrame with timestamp index and OHLCV columns.
    """
    client = _client_once()
    if not client:
        return pd.DataFrame(columns=OHLCV_COLUMNS)
    to_dt = datetime.fromtimestamp(to_ts, tz=UTC).isoformat()
    try:
        r = (
            client.table(TABLE_NAME)
            .select("ts,open,high,low,close,volume")
            .eq("symbol", symbol)
            .eq("timeframe", timeframe)
            .lte("ts", to_dt)
            .order("ts", desc=True)
            .limit(limit)
            .execute()
        )
    except Exception as e:
        logger.warning("Supabase read_tail failed for %s %s: %s", symbol, timeframe, e)
        return pd.DataFrame(columns=OHLCV_COLUMNS)
    if not r.data:
        return pd.DataFrame(columns=OHLCV_COLUMNS)
    df = pd.DataFrame(r.data)
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    df.set_index("ts", inplace=True)
    df.index.name = None
    df = df[OHLCV_COLUMNS].astype(float).sort_index()
    return df


def upsert_bars(symbol: str, timeframe: str, df: pd.DataFrame) -> None:
    """
    Insert or update bars for (symbol, timeframe). Idempotent on (symbol, timeframe, ts).
    No-op if client unavailable or df empty.
    """
    if df is None or df.empty:
        return
    client = _client_once()
    if not client:
        return
    rows: list[dict[str, Any]] = []
    for ts, row in df.iterrows():
        if hasattr(ts, "to_pydatetime"):
            ts = ts.to_pydatetime()
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=UTC)
        rows.append(
            {
                "symbol": symbol,
                "timeframe": timeframe,
                "ts": ts.isoformat(),
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "volume": float(row["volume"]),
            }
        )
    if not rows:
        return
    try:
        # Upsert in chunks to avoid payload limits (e.g. 1000 per batch)
        chunk_size = 500
        for i in range(0, len(rows), chunk_size):
            chunk = rows[i : i + chunk_size]
            client.table(TABLE_NAME).upsert(
                chunk,
                on_conflict="symbol,timeframe,ts",
            ).execute()
        logger.debug("Supabase upsert_bars %s %s: %d rows", symbol, timeframe, len(rows))
    except Exception as e:
        logger.warning("Supabase upsert_bars failed for %s %s: %s", symbol, timeframe, e)


def has_data(symbol: str, timeframe: str) -> bool:
    """Return True if store has any bars for (symbol, timeframe)."""
    client = _client_once()
    if not client:
        return False
    try:
        r = client.table(TABLE_NAME).select("ts").eq("symbol", symbol).eq("timeframe", timeframe).limit(1).execute()
        return bool(r.data and len(r.data) > 0)
    except Exception as e:
        logger.warning("Supabase has_data check failed for %s %s: %s", symbol, timeframe, e)
        return False


def delete(symbol: str, timeframe: str) -> None:
    """Delete all bars for (symbol, timeframe). No-op if client unavailable."""
    client = _client_once()
    if not client:
        return
    try:
        client.table(TABLE_NAME).delete().eq("symbol", symbol).eq("timeframe", timeframe).execute()
        logger.debug("Supabase delete %s %s", symbol, timeframe)
    except Exception as e:
        logger.warning("Supabase delete failed for %s %s: %s", symbol, timeframe, e)


def stats() -> dict[str, Any]:
    """
    Return store stats for monitoring. Uses RPC get_ohlcv_stats if available,
    otherwise returns basic info. Safe when table or client missing.
    """
    base = {"store": "supabase", "table": TABLE_NAME, "directory": ""}
    client = _client_once()
    if not client:
        base["symbol_folders"] = 0
        base["parquet_files"] = 0
        base["row_count"] = None
        base["series_count"] = None
        base["note"] = "Supabase client not configured (SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY)"
        return base
    try:
        r = client.rpc("get_ohlcv_stats").execute()
        data = r.data
        if isinstance(data, list) and len(data) > 0:
            data = data[0]
        if data and isinstance(data, dict):
            base["row_count"] = data.get("row_count")
            base["series_count"] = data.get("series_count")
        else:
            base["row_count"] = None
            base["series_count"] = None
        base["symbol_folders"] = base.get("series_count") or 0
        base["parquet_files"] = base.get("series_count") or 0
        return base
    except Exception as e:
        logger.debug("get_ohlcv_stats RPC not available or failed: %s", e)
        base["row_count"] = None
        base["series_count"] = None
        base["symbol_folders"] = 0
        base["parquet_files"] = 0
        base["note"] = "Table or RPC not created yet; run migrations/001_ohlcv_bars.sql"
        return base
