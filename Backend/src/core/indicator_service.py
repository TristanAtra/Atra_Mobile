"""
src/core/indicator_service.py
Indicator computation helpers, result caching, and param resolution.
"""

import json
import logging
import threading
import time
from typing import Any

import pandas as pd
from fastapi import HTTPException

from config import settings
from src.core.dependencies import redis_client, shared_data_provider
from src.core.indicators import (
    calculate_atr,
    calculate_bollinger,
    calculate_donchian,
    calculate_ema,
    calculate_macd,
    calculate_obv,
    calculate_rsi,
    calculate_sma,
    calculate_williams_r,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Indicator result cache (in-memory + optional Redis)
# ---------------------------------------------------------------------------


class IndicatorResultCache:
    def __init__(self, ttl_seconds: int, redis_client=None, key_prefix: str = "indicator", enabled: bool = True):
        self._ttl_seconds = ttl_seconds
        self._cache: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()
        self._redis = redis_client if enabled else None
        self._key_prefix = key_prefix
        self._enabled = enabled

    def _redis_key(self, key: str) -> str:
        return f"{settings.REDIS_KEY_PREFIX}:{self._key_prefix}:{key}"

    def _is_expired(self, timestamp: float) -> bool:
        return (time.time() - timestamp) > self._ttl_seconds

    def get(self, key: str) -> dict[str, Any] | None:
        if not self._enabled:
            return None
        if self._redis:
            try:
                cached = self._redis.get(self._redis_key(key))
                if cached:
                    entry = json.loads(cached)
                    if not self._is_expired(entry.get("timestamp", 0)):
                        return entry
            except Exception as exc:
                logger.debug(f"Redis get failed: {exc}")
        with self._lock:
            entry = self._cache.get(key)
            if not entry:
                return None
            if self._is_expired(entry.get("timestamp", 0)):
                del self._cache[key]
                return None
            return entry

    def set(self, key: str, entry: dict[str, Any]) -> None:
        if not self._enabled:
            return
        with self._lock:
            self._cache[key] = entry
        if self._redis:
            try:
                self._redis.setex(
                    self._redis_key(key),
                    self._ttl_seconds,
                    json.dumps(entry),
                )
            except Exception as exc:
                logger.debug(f"Redis set failed: {exc}")


indicator_result_cache = IndicatorResultCache(
    settings.CACHE_TTL_MINUTES * 60,
    redis_client=redis_client,
    key_prefix="indicator",
    enabled=settings.INDICATOR_CACHE_ENABLED,
)


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------


def normalize_ts(ts: int | None) -> int | None:
    if ts is None:
        return None
    ts_i = int(ts)
    return ts_i // 1000 if ts_i > 10**12 else ts_i


def timeframe_seconds(tf: str) -> int:
    multiplier, timespan = shared_data_provider._parse_timeframe(tf)
    if timespan == "minute":
        return multiplier * 60
    if timespan == "hour":
        return multiplier * 60 * 60
    if timespan == "week":
        return multiplier * 7 * 60 * 60 * 24
    return multiplier * 60 * 60 * 24


def normalize_indicator_type(ind_type: str) -> str:
    t = ind_type.lower()
    if t in ["boll", "bollinger"]:
        return "bollinger"
    if t in ["donchian", "dc"]:
        return "donchian"
    if t in ["williams", "williamsr", "wr"]:
        return "williams"
    if t in ["obv", "onbalancevolume"]:
        return "obv"
    return t


def indicator_cache_key(
    symbol: str,
    timeframe: str,
    ind_type: str,
    p1: int,
    p2: int,
    p3: int,
    period: int | None,
    std: float | None,
) -> str:
    normalized_type = normalize_indicator_type(ind_type)
    return f"{symbol}|{timeframe}|{normalized_type}|p1={p1}|p2={p2}|p3={p3}|period={period}|std={std}"


def warmup_bars(ind_type: str, a: int, b: int, c: int) -> int:
    t = normalize_indicator_type(ind_type)
    if t == "macd":
        return max(a, b) + c
    if t in ["bollinger", "donchian", "sma", "ema", "rsi", "atr", "williams"]:
        return max(1, a)
    if t == "obv":
        return 1
    return max(1, a)


def trim_result(data: list[dict[str, Any]], origin_from: int | None, origin_to: int | None) -> list[dict[str, Any]]:
    if not data or (origin_from is None and origin_to is None):
        return data
    trimmed = []
    for row in data:
        ts = row.get("time")
        if ts is None:
            continue
        if origin_from is not None and ts < origin_from:
            continue
        if origin_to is not None and ts > origin_to:
            continue
        trimmed.append(row)
    return trimmed


def merge_indicator_series(existing: list[dict[str, Any]], prepend: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not prepend:
        return existing
    merged: dict[int, dict[str, Any]] = {row["time"]: row for row in prepend if "time" in row}
    for row in existing:
        if "time" in row:
            merged[row["time"]] = row
    return [merged[k] for k in sorted(merged.keys())]


def slice_df_by_ts(df: pd.DataFrame, from_ts: int | None, to_ts: int | None) -> pd.DataFrame:
    if from_ts is None and to_ts is None:
        return df
    times = df.index.astype("int64") // 10**9
    mask = pd.Series(True, index=df.index)
    if from_ts is not None:
        mask &= times >= from_ts
    if to_ts is not None:
        mask &= times <= to_ts
    return df.loc[mask]


def resolve_params(params: dict[str, Any]) -> tuple[int, int, int, int | None, float | None]:
    p1 = int(params.get("p1", 14))
    p2 = int(params.get("p2", 26))
    p3 = int(params.get("p3", 9))
    period = params.get("period")
    fast = params.get("fast")
    slow = params.get("slow")
    signal = params.get("signal")
    std = params.get("std")
    if period is not None:
        p1 = int(period)
    if fast is not None:
        p1 = int(fast)
    if slow is not None:
        p2 = int(slow)
    if signal is not None:
        p3 = int(signal)
    return p1, p2, p3, period, std


def compute_indicator_result(
    ind_type: str,
    df: pd.DataFrame,
    times: pd.Series,
    p1: int,
    p2: int,
    p3: int,
    period: int | None,
    std: float | None,
) -> tuple[list[dict[str, Any]], dict[str, str], str]:
    t = normalize_indicator_type(ind_type)

    if t == "rsi":
        rsi = calculate_rsi(df["close"], period=p1)
        out = pd.DataFrame({"time": times, "value": rsi})
        result = out.dropna(subset=["value"]).to_dict(orient="records")
        headers = {
            "Cache-Control": "no-store",
            "X-Indicator-Type": "rsi",
            "X-Indicator-P1": str(p1),
        }
        return result, headers, "rsi"

    if t == "macd":
        try:
            fast_i = int(p1)
            slow_i = int(p2)
            signal_i = int(p3)
        except Exception:
            fast_i, slow_i, signal_i = 12, 26, 9
        if fast_i < 1 or slow_i < 1 or signal_i < 1 or fast_i >= slow_i:
            fast_i, slow_i, signal_i = 12, 26, 9

        macd, sig, hist = calculate_macd(df["close"], fast=fast_i, slow=slow_i, signal=signal_i)
        out = pd.DataFrame({"time": times, "macd": macd, "signal": sig, "histogram": hist})
        result = out.dropna(subset=["macd", "signal", "histogram"]).to_dict(orient="records")
        headers = {
            "Cache-Control": "no-store",
            "X-Indicator-Type": "macd",
            "X-MACD-FAST": str(fast_i),
            "X-MACD-SLOW": str(slow_i),
            "X-MACD-SIGNAL": str(signal_i),
        }
        return result, headers, "macd"

    if t == "sma":
        sma = calculate_sma(df["close"], window=p1)
        out = pd.DataFrame({"time": times, "value": sma})
        result = out.dropna(subset=["value"]).to_dict(orient="records")
        headers = {
            "Cache-Control": "no-store",
            "X-Indicator-Type": "sma",
            "X-Indicator-P1": str(p1),
        }
        return result, headers, "sma"

    if t == "ema":
        try:
            ema_period = int(p1)
        except Exception:
            ema_period = 20
        if ema_period < 1:
            ema_period = 1

        ema = calculate_ema(df["close"], window=ema_period)
        out = pd.DataFrame({"time": times, "value": ema})
        result = out.dropna(subset=["value"]).to_dict(orient="records")
        headers = {
            "Cache-Control": "no-store",
            "X-Indicator-Type": "ema",
            "X-Indicator-P1": str(ema_period),
        }
        return result, headers, "ema"

    if t == "atr":
        try:
            atr_period = int(p1)
        except Exception:
            atr_period = 14
        atr_period = max(1, atr_period)

        atr = calculate_atr(df[["high", "low", "close"]], period=atr_period)
        out = pd.DataFrame({"time": times, "value": atr})
        result = out.dropna(subset=["value"]).to_dict(orient="records")
        headers = {
            "Cache-Control": "no-store",
            "X-Indicator-Type": "atr",
            "X-Indicator-P1": str(atr_period),
        }
        return result, headers, "atr"

    if t == "bollinger":
        bb_period = period if period is not None else 20
        bb_std = std if std is not None else 2.0
        bb_period = max(1, int(bb_period))
        bb_std = max(0.1, float(bb_std))

        upper, middle, lower = calculate_bollinger(df["close"], period=bb_period, std_dev=bb_std)
        out = pd.DataFrame({"time": times, "upper": upper, "middle": middle, "lower": lower})
        result = out.dropna(subset=["upper", "middle", "lower"]).to_dict(orient="records")
        headers = {
            "Cache-Control": "no-store",
            "X-Indicator-Type": "bollinger",
            "X-Bollinger-Period": str(bb_period),
            "X-Bollinger-Std": str(bb_std),
        }
        return result, headers, "bollinger"

    if t == "donchian":
        dc_period = period if period is not None else (int(p1) if p1 else 20)
        dc_period = max(1, int(dc_period))

        upper, middle, lower = calculate_donchian(df[["high", "low"]], period=dc_period)
        out = pd.DataFrame({"time": times, "upper": upper, "middle": middle, "lower": lower})
        result = out.dropna(subset=["upper", "middle", "lower"]).to_dict(orient="records")
        headers = {
            "Cache-Control": "no-store",
            "X-Indicator-Type": "donchian",
            "X-Donchian-Period": str(dc_period),
        }
        return result, headers, "donchian"

    if t == "williams":
        wr_period = period if period is not None else (int(p1) if p1 else 14)
        wr_period = max(1, int(wr_period))

        williams_r = calculate_williams_r(df[["high", "low", "close"]], period=wr_period)
        out = pd.DataFrame({"time": times, "value": williams_r})
        result = out.dropna(subset=["value"]).to_dict(orient="records")
        headers = {
            "Cache-Control": "no-store",
            "X-Indicator-Type": "williams",
            "X-Williams-Period": str(wr_period),
        }
        return result, headers, "williams"

    if t == "obv":
        obv_cols = ["close"]
        if "volume" in df.columns:
            volume_series = df["volume"]
            has_meaningful_volume = not volume_series.isna().all() and (volume_series.fillna(0) != 0).any()
            if has_meaningful_volume:
                obv_cols.append("volume")
        if "high" in df.columns and "low" in df.columns:
            obv_cols.extend(["high", "low"])

        valid_mask = df["close"].notna()
        if not valid_mask.any():
            raise HTTPException(404, "No valid close prices for OBV calculation")

        obv = calculate_obv(df[obv_cols])
        out = pd.DataFrame({"time": times, "value": obv})
        out = out[valid_mask]
        result = out.dropna(subset=["value"]).to_dict(orient="records")
        headers = {
            "Cache-Control": "no-store",
            "X-Indicator-Type": "obv",
        }
        return result, headers, "obv"

    return [], {"Cache-Control": "no-store"}, t
