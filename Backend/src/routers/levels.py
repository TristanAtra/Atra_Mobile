"""
src/routers/levels.py
Swing level detection endpoints (support/resistance).
"""

import threading
import time

import pandas as pd
from fastapi import APIRouter

from src.core.dependencies import shared_data_provider
from src.strategies.breakout import SwingZoneDetector

router = APIRouter()

# In-memory cache for swing levels: key -> (result_list, expiry_ts)
_swing_levels_cache: dict[tuple[str, str, float, int | None], tuple[list[dict], float]] = {}
_swing_levels_cache_lock = threading.Lock()
_SWING_LEVELS_CACHE_TTL_SEC = 90

_BATCH_SENSITIVITY_VALUES = [0.1, 0.5, 1.0]


def _format_and_deduplicate_levels(raw_levels: list, df: pd.DataFrame, window: int) -> list:
    """Shared formatting and deduplication for swing levels."""
    formatted = []
    for lvl in raw_levels:
        event_idx = lvl["index"]
        half_span = window
        start_idx = max(0, event_idx - half_span)
        end_idx = min(len(df) - 1, event_idx + half_span)
        formatted.append(
            {
                "price": lvl["price"],
                "type": lvl["type"],
                "start_ts": int(pd.Timestamp(df.index[start_idx]).timestamp()),
                "end_ts": int(pd.Timestamp(df.index[end_idx]).timestamp()),
            }
        )

    def _price_pct_distance(p1: float, p2: float) -> float:
        lo = min(p1, p2)
        return abs(p1 - p2) / lo if lo > 0 else 0.0

    def _time_overlap(a: dict, b: dict) -> bool:
        return a["start_ts"] <= b["end_ts"] and b["start_ts"] <= a["end_ts"]

    filtered = []
    for level_type in ("support", "resistance"):
        same_type = [f for f in formatted if f["type"] == level_type]
        same_type.sort(key=lambda x: x["price"], reverse=True)
        kept = []
        for level in same_type:
            if any(_time_overlap(level, k) and _price_pct_distance(level["price"], k["price"]) < 0.003 for k in kept):
                continue
            kept.append(level)
        filtered.extend(kept)
    return filtered


@router.get("/levels/swing/{symbol}/{timeframe}")
def get_swing_levels(symbol: str, timeframe: str, sensitivity: float = 0.5, from_timestamp: int | None = None):
    fmt_symbol = symbol
    sensitivity = max(0.1, min(1.0, float(sensitivity)))
    cache_key = (fmt_symbol, timeframe, sensitivity, from_timestamp)
    with _swing_levels_cache_lock:
        if cache_key in _swing_levels_cache:
            cached_result, expiry_ts = _swing_levels_cache[cache_key]
            if time.time() < expiry_ts:
                return cached_result
            del _swing_levels_cache[cache_key]

    # Use fetch_data_range if from_timestamp is provided to get full historical data range.
    # Allow up to 2 years so S/R matches all bars on chart (parquet filled by historical pagination).
    if from_timestamp:
        df = shared_data_provider.fetch_data_range(
            fmt_symbol, timeframe, from_timestamp=from_timestamp, max_lookback_days_override=730
        )
    else:
        df = shared_data_provider.fetch_data(fmt_symbol, timeframe)
    if df is None:
        return []

    # Cap bars only when using default recent data (no explicit range requested).
    # When from_timestamp is set, user requested full visible range — compute S/R for all bars.
    _SWING_LEVELS_MAX_BARS = 5000
    if not from_timestamp and len(df) > _SWING_LEVELS_MAX_BARS:
        df = df.tail(_SWING_LEVELS_MAX_BARS).copy()

    raw_window = int(33 - (sensitivity * 30))
    # Allow windows up to 100 for major structure detection (Phase 1: Window Optimization)
    window = max(3, min(raw_window, 100))

    detector = SwingZoneDetector(df, window=window)
    raw_levels = detector.get_levels()

    formatted = []
    for lvl in raw_levels:
        event_idx = lvl["index"]

        # Level centered on pivotal point (midpoint of line = swing bar)
        half_span = window
        start_idx = max(0, event_idx - half_span)
        end_idx = min(len(df) - 1, event_idx + half_span)

        formatted.append(
            {
                "price": lvl["price"],
                "type": lvl["type"],
                "start_ts": int(pd.Timestamp(df.index[start_idx]).timestamp()),
                "end_ts": int(pd.Timestamp(df.index[end_idx]).timestamp()),
            }
        )

    # If two levels of the same type are <0.3% apart and overlap in time, keep only the highest
    def _price_pct_distance(p1: float, p2: float) -> float:
        lo = min(p1, p2)
        return abs(p1 - p2) / lo if lo > 0 else 0.0

    def _time_overlap(a: dict, b: dict) -> bool:
        return a["start_ts"] <= b["end_ts"] and b["start_ts"] <= a["end_ts"]

    filtered = []
    for level_type in ("support", "resistance"):
        same_type = [f for f in formatted if f["type"] == level_type]
        same_type.sort(key=lambda x: x["price"], reverse=True)  # highest first
        kept = []
        for level in same_type:
            if any(_time_overlap(level, k) and _price_pct_distance(level["price"], k["price"]) < 0.003 for k in kept):
                continue
            kept.append(level)
        filtered.extend(kept)

    with _swing_levels_cache_lock:
        _swing_levels_cache[cache_key] = (filtered, time.time() + _SWING_LEVELS_CACHE_TTL_SEC)
        # Prune expired entries to avoid unbounded growth
        now = time.time()
        expired = [k for k, (_, exp) in list(_swing_levels_cache.items()) if exp <= now]
        for k in expired:
            del _swing_levels_cache[k]

    return filtered


@router.get("/levels/swing/{symbol}/{timeframe}/batch")
def get_swing_levels_batch(symbol: str, timeframe: str, from_timestamp: int | None = None):
    """Compute S/R levels for all 3 sensitivity presets (0.1, 0.5, 1.0) in one call."""
    fmt_symbol = symbol

    batch_cache_key = (fmt_symbol, timeframe, "batch", from_timestamp)
    with _swing_levels_cache_lock:
        if batch_cache_key in _swing_levels_cache:
            cached_result, expiry_ts = _swing_levels_cache[batch_cache_key]
            if time.time() < expiry_ts:
                return cached_result
            del _swing_levels_cache[batch_cache_key]

    if from_timestamp:
        df = shared_data_provider.fetch_data_range(
            fmt_symbol, timeframe, from_timestamp=from_timestamp, max_lookback_days_override=730
        )
    else:
        df = shared_data_provider.fetch_data(fmt_symbol, timeframe)
    if df is None:
        return {str(s): [] for s in _BATCH_SENSITIVITY_VALUES}

    _SWING_LEVELS_MAX_BARS = 5000
    if not from_timestamp and len(df) > _SWING_LEVELS_MAX_BARS:
        df = df.tail(_SWING_LEVELS_MAX_BARS).copy()

    results = {}
    for sens in _BATCH_SENSITIVITY_VALUES:
        raw_window = int(33 - (sens * 30))
        window = max(3, min(raw_window, 100))
        detector = SwingZoneDetector(df, window=window)
        raw_levels = detector.get_levels()
        filtered = _format_and_deduplicate_levels(raw_levels, df, window)
        results[str(sens)] = filtered

        single_cache_key = (fmt_symbol, timeframe, sens, from_timestamp)
        with _swing_levels_cache_lock:
            _swing_levels_cache[single_cache_key] = (filtered, time.time() + _SWING_LEVELS_CACHE_TTL_SEC)

    with _swing_levels_cache_lock:
        _swing_levels_cache[batch_cache_key] = (results, time.time() + _SWING_LEVELS_CACHE_TTL_SEC)
        now = time.time()
        expired = [k for k, (_, exp) in list(_swing_levels_cache.items()) if exp <= now]
        for k in expired:
            del _swing_levels_cache[k]

    return results
