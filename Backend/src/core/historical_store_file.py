"""
src/core/historical_store_file.py
File-based persistent store for OHLCV bars (historical_data/*.parquet).
Same interface as historical_store_supabase for use by DataProvider.
"""

import logging
from pathlib import Path
from typing import Any

import pandas as pd

from src.core.validation import safe_path_within, validate_symbol, validate_timeframe

logger = logging.getLogger(__name__)

OHLCV_COLUMNS = ["open", "high", "low", "close", "volume"]


def _get_base_dir() -> Path | None:
    try:
        from config import settings

        return Path(settings.HISTORICAL_DATA_DIR)
    except Exception:
        return None


def _safe_symbol(symbol: str) -> str:
    """Symbol safe for folder name (matches data_provider and backfill)."""
    validated = validate_symbol(symbol)
    return validated.replace(":", "_").replace("/", "_").upper()


def _path(symbol: str, timeframe: str) -> Path | None:
    """Path to Parquet file: historical_data/SAFE_SYMBOL/timeframe.parquet.

    Validates inputs and ensures the resolved path stays within the
    base directory to prevent path-traversal attacks.
    """
    base = _get_base_dir()
    if base is None:
        return None
    safe_sym = _safe_symbol(symbol)
    safe_tf = validate_timeframe(timeframe)
    return safe_path_within(base, safe_sym, f"{safe_tf}.parquet")


def read(symbol: str, timeframe: str) -> pd.DataFrame | None:
    """Load all bars for (symbol, timeframe). Returns None if missing or on error."""
    path = _path(symbol, timeframe)
    if path is None or not path.exists():
        return None
    try:
        df = pd.read_parquet(path)
        if df is None or df.empty:
            return None
        return df[OHLCV_COLUMNS].astype(float) if all(c in df.columns for c in OHLCV_COLUMNS) else df
    except Exception as e:
        logger.warning("File store read failed for %s %s: %s", symbol, timeframe, e)
        return None


def read_range(symbol: str, timeframe: str, from_ts: int, to_ts: int) -> pd.DataFrame:
    """Load bars in [from_ts, to_ts] (unix seconds). Returns empty DataFrame if missing/error."""
    df = read(symbol, timeframe)
    if df is None or df.empty:
        return pd.DataFrame(columns=OHLCV_COLUMNS)
    from_dt = pd.to_datetime(from_ts, unit="s", utc=True)
    to_dt = pd.to_datetime(to_ts, unit="s", utc=True)
    mask = (df.index >= from_dt) & (df.index <= to_dt)
    return df.loc[mask]


def read_tail(symbol: str, timeframe: str, to_ts: int, limit: int) -> pd.DataFrame:
    """Load up to limit bars with ts <= to_ts, ascending."""
    df = read(symbol, timeframe)
    if df is None or df.empty:
        return pd.DataFrame(columns=OHLCV_COLUMNS)
    to_dt = pd.to_datetime(to_ts, unit="s", utc=True)
    mask = df.index <= to_dt
    subset = df.loc[mask].tail(limit)
    return subset


def upsert_bars(symbol: str, timeframe: str, df: pd.DataFrame) -> None:
    """Merge bars into file (read existing, concat, dedupe, write). No-op if df empty."""
    if df is None or df.empty:
        return
    path = _path(symbol, timeframe)
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = read(symbol, timeframe)
    if existing is not None and not existing.empty:
        combined = pd.concat([existing, df], axis=0)
        combined = combined[~combined.index.duplicated(keep="last")]
        combined.sort_index(inplace=True)
        out = combined
    else:
        out = df
    try:
        out.to_parquet(path, index=True)
        logger.debug("File store upsert_bars %s %s: %d rows", symbol, timeframe, len(out))
    except Exception as e:
        logger.warning("File store upsert_bars failed for %s %s: %s", symbol, timeframe, e)


def delete(symbol: str, timeframe: str) -> None:
    """Remove Parquet file for (symbol, timeframe)."""
    path = _path(symbol, timeframe)
    if path is None or not path.exists():
        return
    try:
        path.unlink()
        logger.debug("File store delete %s %s", symbol, timeframe)
    except Exception as e:
        logger.warning("File store delete failed for %s %s: %s", symbol, timeframe, e)


def has_data(symbol: str, timeframe: str) -> bool:
    """Return True if store has any bars for (symbol, timeframe)."""
    path = _path(symbol, timeframe)
    return path is not None and path.exists()


def stats() -> dict[str, Any]:
    """Return store stats for monitoring (no internal paths exposed)."""
    base = _get_base_dir()
    default = {
        "store": "historical_data",
        "symbol_folders": 0,
        "parquet_files": 0,
    }
    if base is None:
        return default
    try:
        symbol_dirs = [d for d in base.iterdir() if d.is_dir()]
        files = sum(1 for d in symbol_dirs for _ in d.glob("*.parquet"))
        default["symbol_folders"] = len(symbol_dirs)
        default["parquet_files"] = files
    except Exception:
        pass
    return default
