"""
src/routers/indicators.py
Single and batch indicator computation endpoints.
"""

import logging
import time
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse

from src.core.dependencies import shared_data_provider
from src.core.indicator_service import (
    compute_indicator_result,
    indicator_cache_key,
    indicator_result_cache,
    merge_indicator_series,
    normalize_indicator_type,
    normalize_ts,
    resolve_params,
    slice_df_by_ts,
    timeframe_seconds,
    trim_result,
    warmup_bars,
)
from src.models.schemas import BatchIndicatorRequest

logger = logging.getLogger(__name__)

router = APIRouter()


_MAX_PERIOD = 1000


@router.get("/indicators/{type}/{symbol}/{timeframe}")
def get_indicator(
    type: str,
    symbol: str,
    timeframe: str,
    p1: int = Query(14, ge=1, le=_MAX_PERIOD),
    p2: int = Query(26, ge=1, le=_MAX_PERIOD),
    p3: int = Query(9, ge=1, le=_MAX_PERIOD),
    period: int | None = Query(None, ge=1, le=_MAX_PERIOD),
    fast: int | None = Query(None, ge=1, le=_MAX_PERIOD),
    slow: int | None = Query(None, ge=1, le=_MAX_PERIOD),
    signal: int | None = Query(None, ge=1, le=_MAX_PERIOD),
    std: float | None = Query(None, ge=0.1, le=10.0),
    from_ts: int | None = Query(None, alias="from"),
    to_ts: int | None = Query(None, alias="to"),
    warmup: bool | None = Query(None),
):
    request_start = time.perf_counter()
    if period is not None:
        p1 = period
    if fast is not None:
        p1 = fast
    if slow is not None:
        p2 = slow
    if signal is not None:
        p3 = signal

    fmt_symbol = symbol
    original_from = normalize_ts(from_ts)
    original_to = normalize_ts(to_ts)
    warmup_enabled = (from_ts is not None or to_ts is not None) and (warmup is not False)
    cache_key = indicator_cache_key(fmt_symbol, timeframe, type, int(p1), int(p2), int(p3), period, std)
    fetch_ms = 0.0

    def _log_indicator(label: str, rows: int, compute_start: float) -> None:
        compute_ms = (time.perf_counter() - compute_start) * 1000
        total_ms = (time.perf_counter() - request_start) * 1000
        logger.debug(
            "[Indicator] type=%s symbol=%s timeframe=%s from=%s to=%s rows=%s fetch_ms=%.2f compute_ms=%.2f total_ms=%.2f",
            label,
            symbol,
            timeframe,
            original_from,
            original_to,
            rows,
            fetch_ms,
            compute_ms,
            total_ms,
        )

    cache_entry = indicator_result_cache.get(cache_key)
    if cache_entry and original_from is not None and original_to is not None:
        entry_from = cache_entry.get("from")
        entry_to = cache_entry.get("to")
        if entry_from is not None and entry_to is not None:
            if original_from >= entry_from and original_to <= entry_to:
                compute_start = time.perf_counter()
                result = trim_result(cache_entry.get("data", []), original_from, original_to)
                headers = cache_entry.get("headers", {"Cache-Control": "no-store"})
                label = cache_entry.get("label", normalize_indicator_type(type))
                _log_indicator(label, len(result), compute_start)
                return JSONResponse(content=result, headers=headers)

            if original_to <= entry_to and original_from < entry_from:
                segment_from = original_from
                segment_to = entry_from
                segment_fetch_from = segment_from
                if warmup_enabled and segment_from is not None:
                    bars = warmup_bars(type.lower(), int(p1), int(p2), int(p3))
                    segment_fetch_from = max(0, segment_from - (bars * timeframe_seconds(timeframe)))
                fetch_start = time.perf_counter()
                segment_df = shared_data_provider.fetch_data_range(
                    fmt_symbol, timeframe, segment_fetch_from, segment_to
                )
                fetch_ms = (time.perf_counter() - fetch_start) * 1000
                if segment_df is not None and not segment_df.empty:
                    segment_times = segment_df.index.astype("int64") // 10**9
                    compute_start = time.perf_counter()
                    segment_result, headers, label = compute_indicator_result(
                        type,
                        segment_df,
                        segment_times,
                        int(p1),
                        int(p2),
                        int(p3),
                        period,
                        std,
                    )
                    segment_result = trim_result(segment_result, segment_from, segment_to)
                    merged = merge_indicator_series(cache_entry.get("data", []), segment_result)
                    indicator_result_cache.set(
                        cache_key,
                        {
                            "from": segment_from,
                            "to": entry_to,
                            "data": merged,
                            "headers": headers,
                            "label": label,
                            "timestamp": time.time(),
                        },
                    )
                    result = trim_result(merged, original_from, original_to)
                    _log_indicator(label, len(result), compute_start)
                    return JSONResponse(content=result, headers=headers)

    range_from = original_from
    range_to = original_to
    if warmup_enabled and original_from is not None:
        bars = warmup_bars(type.lower(), int(p1), int(p2), int(p3))
        range_from = max(0, original_from - (bars * timeframe_seconds(timeframe)))

    fetch_start = time.perf_counter()
    if from_ts is not None or to_ts is not None:
        df = shared_data_provider.fetch_data_range(fmt_symbol, timeframe, range_from, range_to)
    else:
        df = shared_data_provider.fetch_data(fmt_symbol, timeframe)
    fetch_ms = (time.perf_counter() - fetch_start) * 1000

    if df is None:
        raise HTTPException(404, "No data")

    times = df.index.astype("int64") // 10**9
    compute_start = time.perf_counter()
    result, headers, label = compute_indicator_result(type, df, times, int(p1), int(p2), int(p3), period, std)
    result = trim_result(result, original_from, original_to) if warmup_enabled else result
    if original_from is not None and original_to is not None:
        indicator_result_cache.set(
            cache_key,
            {
                "from": original_from,
                "to": original_to,
                "data": result,
                "headers": headers,
                "label": label,
                "timestamp": time.time(),
            },
        )
    _log_indicator(label, len(result), compute_start)
    return JSONResponse(content=result, headers=headers)


@router.post("/indicators/batch")
def get_indicator_batch(payload: BatchIndicatorRequest):
    request_start = time.perf_counter()
    if not payload.indicators:
        return {"data": {}, "errors": []}

    fmt_symbol = payload.symbol
    original_from = normalize_ts(payload.from_ts)
    original_to = normalize_ts(payload.to_ts)
    warmup_enabled = (payload.from_ts is not None or payload.to_ts is not None) and (payload.warmup is not False)

    data: dict[str, Any] = {}
    errors: list[dict[str, Any]] = []
    items_to_compute: list[tuple] = []
    max_bars = 0
    for item in payload.indicators:
        params = item.params or {}
        p1, p2, p3, period, std = resolve_params(params)
        cache_key = indicator_cache_key(fmt_symbol, payload.timeframe, item.type, p1, p2, p3, period, std)
        cache_entry = indicator_result_cache.get(cache_key)
        key = item.key or item.type

        if cache_entry and original_from is not None and original_to is not None:
            entry_from = cache_entry.get("from")
            entry_to = cache_entry.get("to")
            if entry_from is not None and entry_to is not None:
                if original_from >= entry_from and original_to <= entry_to:
                    data[key] = trim_result(cache_entry.get("data", []), original_from, original_to)
                    continue
                if original_to <= entry_to and original_from < entry_from:
                    items_to_compute.append((item, p1, p2, p3, period, std, cache_entry, cache_key, "prepend"))
                    max_bars = max(max_bars, warmup_bars(item.type, p1, p2, p3))
                    continue

        items_to_compute.append((item, p1, p2, p3, period, std, cache_entry, cache_key, "full"))
        max_bars = max(max_bars, warmup_bars(item.type, p1, p2, p3))

    range_from = original_from
    range_to = original_to
    if warmup_enabled and original_from is not None and max_bars > 0:
        range_from = max(0, original_from - (max_bars * timeframe_seconds(payload.timeframe)))

    fetch_ms = 0.0
    df = None
    times = None

    if items_to_compute:
        fetch_start = time.perf_counter()
        if payload.from_ts is not None or payload.to_ts is not None:
            df = shared_data_provider.fetch_data_range(fmt_symbol, payload.timeframe, range_from, range_to)
        else:
            df = shared_data_provider.fetch_data(fmt_symbol, payload.timeframe)
        fetch_ms = (time.perf_counter() - fetch_start) * 1000

        if df is None:
            raise HTTPException(404, "No data")

        times = df.index.astype("int64") // 10**9

    for item, p1, p2, p3, period, std, cache_entry, cache_key, mode in items_to_compute:
        key = item.key or item.type
        compute_start = time.perf_counter()
        try:
            if mode == "prepend" and cache_entry and original_from is not None:
                entry_from = cache_entry.get("from")
                if entry_from is not None:
                    segment_from = original_from
                    segment_to = entry_from
                    segment_fetch_from = segment_from
                    if warmup_enabled:
                        bars = warmup_bars(item.type, p1, p2, p3)
                        segment_fetch_from = max(0, segment_from - (bars * timeframe_seconds(payload.timeframe)))
                    if df is None:
                        df = shared_data_provider.fetch_data_range(
                            fmt_symbol, payload.timeframe, segment_fetch_from, segment_to
                        )
                        times = df.index.astype("int64") // 10**9 if df is not None else None
                    segment_df = slice_df_by_ts(df, segment_fetch_from, segment_to) if df is not None else None
                    if segment_df is not None and not segment_df.empty:
                        segment_times = segment_df.index.astype("int64") // 10**9
                        segment_result, headers, label = compute_indicator_result(
                            item.type, segment_df, segment_times, p1, p2, p3, period, std
                        )
                        segment_result = trim_result(segment_result, segment_from, segment_to)
                        merged = merge_indicator_series(cache_entry.get("data", []), segment_result)
                        indicator_result_cache.set(
                            cache_key,
                            {
                                "from": segment_from,
                                "to": cache_entry.get("to"),
                                "data": merged,
                                "headers": headers,
                                "label": label,
                                "timestamp": time.time(),
                            },
                        )
                        result = trim_result(merged, original_from, original_to)
                        data[key] = result
                        compute_ms = (time.perf_counter() - compute_start) * 1000
                        logger.debug(
                            "[IndicatorBatch] key=%s type=%s rows=%s fetch_ms=%.2f compute_ms=%.2f mode=prepend",
                            key,
                            label,
                            len(result),
                            fetch_ms,
                            compute_ms,
                        )
                        continue

            result, headers, label = compute_indicator_result(item.type, df, times, p1, p2, p3, period, std)
            result = trim_result(result, original_from, original_to) if warmup_enabled else result
            data[key] = result
            if original_from is not None and original_to is not None:
                indicator_result_cache.set(
                    cache_key,
                    {
                        "from": original_from,
                        "to": original_to,
                        "data": result,
                        "headers": headers,
                        "label": label,
                        "timestamp": time.time(),
                    },
                )
            compute_ms = (time.perf_counter() - compute_start) * 1000
            logger.debug(
                "[IndicatorBatch] key=%s type=%s rows=%s fetch_ms=%.2f compute_ms=%.2f mode=full",
                key,
                label,
                len(result),
                fetch_ms,
                compute_ms,
            )
        except HTTPException as e:
            logger.warning("IndicatorBatch item %s/%s failed: %s", key, item.type, e.detail)
            errors.append({"key": key, "type": item.type, "message": "Indicator calculation failed"})
            data[key] = []
        except Exception:
            logger.exception("IndicatorBatch item %s/%s unexpected error", key, item.type)
            errors.append({"key": key, "type": item.type, "message": "Indicator calculation failed"})
            data[key] = []

    total_ms = (time.perf_counter() - request_start) * 1000
    logger.debug(
        "[IndicatorBatch] symbol=%s timeframe=%s indicators=%s total_ms=%.2f errors=%s",
        payload.symbol,
        payload.timeframe,
        len(payload.indicators),
        total_ms,
        len(errors),
    )
    return {"data": data, "errors": errors}
