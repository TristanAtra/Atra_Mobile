"""
Tests for src/core/indicator_service.py
Covers helper functions, IndicatorResultCache, and compute_indicator_result.
"""

import time
from unittest.mock import MagicMock

import pandas as pd
import pytest

from src.core.indicator_service import (
    IndicatorResultCache,
    compute_indicator_result,
    indicator_cache_key,
    merge_indicator_series,
    normalize_indicator_type,
    normalize_ts,
    resolve_params,
    slice_df_by_ts,
    timeframe_seconds,
    trim_result,
    warmup_bars,
)

# ───────────────────── normalize_ts ─────────────────────


class TestNormalizeTs:
    def test_none_returns_none(self):
        assert normalize_ts(None) is None

    def test_seconds_timestamp_unchanged(self):
        assert normalize_ts(1700000000) == 1700000000

    def test_milliseconds_converted(self):
        assert normalize_ts(1700000000000) == 1700000000

    def test_string_numeric(self):
        assert normalize_ts("1700000000") == 1700000000


# ───────────────────── timeframe_seconds ─────────────────────


class TestTimeframeSeconds:
    def test_minute(self):
        assert timeframe_seconds("1m") == 60

    def test_five_minutes(self):
        assert timeframe_seconds("5m") == 300

    def test_fifteen_minutes(self):
        assert timeframe_seconds("15m") == 900

    def test_thirty_minutes(self):
        assert timeframe_seconds("30m") == 1800

    def test_hour(self):
        assert timeframe_seconds("1h") == 3600

    def test_four_hours(self):
        assert timeframe_seconds("4h") == 14400

    def test_day(self):
        assert timeframe_seconds("1d") == 86400

    def test_week(self):
        assert timeframe_seconds("1w") == 604800


# ───────────────────── normalize_indicator_type ─────────────────────


class TestNormalizeIndicatorType:
    @pytest.mark.parametrize(
        "raw, expected",
        [
            ("boll", "bollinger"),
            ("bollinger", "bollinger"),
            ("BOLL", "bollinger"),
            ("donchian", "donchian"),
            ("dc", "donchian"),
            ("williams", "williams"),
            ("williamsr", "williams"),
            ("wr", "williams"),
            ("obv", "obv"),
            ("onbalancevolume", "obv"),
            ("rsi", "rsi"),
            ("macd", "macd"),
            ("sma", "sma"),
        ],
    )
    def test_aliases(self, raw, expected):
        assert normalize_indicator_type(raw) == expected


# ───────────────────── indicator_cache_key ─────────────────────


class TestIndicatorCacheKey:
    def test_basic(self):
        result = indicator_cache_key("AAPL", "1d", "rsi", 14, 0, 0, None, None)
        assert "AAPL" in result
        assert "1d" in result
        assert "rsi" in result

    def test_bollinger_alias_normalized(self):
        result = indicator_cache_key("AAPL", "1d", "boll", 20, 0, 0, 20, 2.0)
        assert "bollinger" in result


# ───────────────────── warmup_bars ─────────────────────


class TestWarmupBars:
    def test_macd(self):
        assert warmup_bars("macd", 12, 26, 9) == 35

    def test_sma(self):
        assert warmup_bars("sma", 20, 0, 0) == 20

    def test_rsi(self):
        assert warmup_bars("rsi", 14, 0, 0) == 14

    def test_bollinger(self):
        assert warmup_bars("bollinger", 20, 0, 0) == 20

    def test_obv(self):
        assert warmup_bars("obv", 0, 0, 0) == 1

    def test_unknown(self):
        assert warmup_bars("xyz", 10, 0, 0) == 10


# ───────────────────── trim_result ─────────────────────


class TestTrimResult:
    def test_empty_data(self):
        assert trim_result([], None, None) == []

    def test_no_bounds_returns_all(self):
        data = [{"time": 100}, {"time": 200}]
        assert trim_result(data, None, None) == data

    def test_from_filter(self):
        data = [{"time": 100}, {"time": 200}, {"time": 300}]
        assert trim_result(data, 200, None) == [{"time": 200}, {"time": 300}]

    def test_to_filter(self):
        data = [{"time": 100}, {"time": 200}, {"time": 300}]
        assert trim_result(data, None, 200) == [{"time": 100}, {"time": 200}]

    def test_both_filters(self):
        data = [{"time": 100}, {"time": 200}, {"time": 300}]
        assert trim_result(data, 150, 250) == [{"time": 200}]

    def test_skips_missing_time(self):
        data = [{"time": 100}, {"value": 42}, {"time": 200}]
        assert trim_result(data, 50, 250) == [{"time": 100}, {"time": 200}]


# ───────────────────── merge_indicator_series ─────────────────────


class TestMergeIndicatorSeries:
    def test_empty_prepend(self):
        existing = [{"time": 100, "v": 1}]
        assert merge_indicator_series(existing, []) == existing

    def test_merge_and_sort(self):
        existing = [{"time": 200, "v": 2}]
        prepend = [{"time": 100, "v": 1}]
        result = merge_indicator_series(existing, prepend)
        assert [r["time"] for r in result] == [100, 200]

    def test_overlap_keeps_existing(self):
        existing = [{"time": 100, "v": "new"}]
        prepend = [{"time": 100, "v": "old"}]
        result = merge_indicator_series(existing, prepend)
        assert len(result) == 1
        assert result[0]["v"] == "new"


# ───────────────────── slice_df_by_ts ─────────────────────


class TestSliceDfByTs:
    @pytest.fixture
    def ts_df(self):
        idx = pd.date_range("2024-01-01", periods=5, freq="D")
        return pd.DataFrame({"close": range(5)}, index=idx)

    def test_no_bounds(self, ts_df):
        result = slice_df_by_ts(ts_df, None, None)
        assert len(result) == 5

    def test_from_only(self, ts_df):
        from_ts = int(pd.Timestamp("2024-01-03").timestamp())
        result = slice_df_by_ts(ts_df, from_ts, None)
        assert len(result) == 3

    def test_to_only(self, ts_df):
        to_ts = int(pd.Timestamp("2024-01-03").timestamp())
        result = slice_df_by_ts(ts_df, None, to_ts)
        assert len(result) == 3

    def test_both_bounds(self, ts_df):
        from_ts = int(pd.Timestamp("2024-01-02").timestamp())
        to_ts = int(pd.Timestamp("2024-01-04").timestamp())
        result = slice_df_by_ts(ts_df, from_ts, to_ts)
        assert len(result) == 3


# ───────────────────── resolve_params ─────────────────────


class TestResolveParams:
    def test_defaults(self):
        p1, p2, p3, period, std = resolve_params({})
        assert (p1, p2, p3) == (14, 26, 9)
        assert period is None
        assert std is None

    def test_explicit_p_values(self):
        p1, p2, p3, _, _ = resolve_params({"p1": 20, "p2": 50, "p3": 12})
        assert (p1, p2, p3) == (20, 50, 12)

    def test_period_overrides_p1(self):
        p1, _, _, period, _ = resolve_params({"period": 30})
        assert p1 == 30
        assert period == 30

    def test_fast_slow_signal_override(self):
        p1, p2, p3, _, _ = resolve_params({"fast": 8, "slow": 21, "signal": 5})
        assert (p1, p2, p3) == (8, 21, 5)

    def test_std_passthrough(self):
        _, _, _, _, std = resolve_params({"std": 2.5})
        assert std == 2.5


# ───────────────────── IndicatorResultCache ─────────────────────


class TestIndicatorResultCache:
    def test_get_empty_returns_none(self):
        cache = IndicatorResultCache(ttl_seconds=60, redis_client=None, enabled=True)
        assert cache.get("missing") is None

    def test_set_and_get(self):
        cache = IndicatorResultCache(ttl_seconds=60, redis_client=None, enabled=True)
        entry = {"timestamp": time.time(), "data": [1, 2, 3]}
        cache.set("key1", entry)
        assert cache.get("key1") == entry

    def test_expired_entry_returns_none(self):
        cache = IndicatorResultCache(ttl_seconds=1, redis_client=None, enabled=True)
        entry = {"timestamp": time.time() - 5, "data": [1]}
        cache.set("key1", entry)
        assert cache.get("key1") is None

    def test_disabled_cache(self):
        cache = IndicatorResultCache(ttl_seconds=60, redis_client=None, enabled=False)
        cache.set("key1", {"timestamp": time.time(), "data": [1]})
        assert cache.get("key1") is None

    def test_redis_get_hit(self):
        mock_redis = MagicMock()
        import json

        entry = {"timestamp": time.time(), "data": [1]}
        mock_redis.get.return_value = json.dumps(entry)
        cache = IndicatorResultCache(ttl_seconds=60, redis_client=mock_redis, enabled=True)
        result = cache.get("key1")
        assert result is not None
        assert result["data"] == [1]

    def test_redis_get_expired(self):
        mock_redis = MagicMock()
        import json

        entry = {"timestamp": time.time() - 120, "data": [1]}
        mock_redis.get.return_value = json.dumps(entry)
        cache = IndicatorResultCache(ttl_seconds=60, redis_client=mock_redis, enabled=True)
        assert cache.get("key1") is None

    def test_redis_set_called(self):
        mock_redis = MagicMock()
        cache = IndicatorResultCache(ttl_seconds=60, redis_client=mock_redis, enabled=True)
        entry = {"timestamp": time.time(), "data": [1]}
        cache.set("key1", entry)
        mock_redis.setex.assert_called_once()

    def test_redis_get_exception_falls_back(self):
        mock_redis = MagicMock()
        mock_redis.get.side_effect = ConnectionError("down")
        cache = IndicatorResultCache(ttl_seconds=60, redis_client=mock_redis, enabled=True)
        entry = {"timestamp": time.time(), "data": [1]}
        with cache._lock:
            cache._cache["key1"] = entry
        result = cache.get("key1")
        assert result is not None

    def test_redis_set_exception_still_sets_local(self):
        mock_redis = MagicMock()
        mock_redis.setex.side_effect = ConnectionError("down")
        cache = IndicatorResultCache(ttl_seconds=60, redis_client=mock_redis, enabled=True)
        entry = {"timestamp": time.time(), "data": [1]}
        cache.set("key1", entry)
        assert cache._cache.get("key1") == entry


# ───────────────────── compute_indicator_result ─────────────────────


class TestComputeIndicatorResult:
    @pytest.fixture
    def df_and_times(self, ohlcv_df):
        times = ohlcv_df.index.astype("int64") // 10**9
        return ohlcv_df, times

    def test_rsi(self, df_and_times):
        df, times = df_and_times
        result, headers, name = compute_indicator_result("rsi", df, times, 14, 0, 0, None, None)
        assert name == "rsi"
        assert headers["X-Indicator-Type"] == "rsi"
        assert len(result) > 0
        assert "time" in result[0] and "value" in result[0]

    def test_macd(self, df_and_times):
        df, times = df_and_times
        result, headers, name = compute_indicator_result("macd", df, times, 12, 26, 9, None, None)
        assert name == "macd"
        assert "X-MACD-FAST" in headers
        assert len(result) > 0
        assert "macd" in result[0]

    def test_macd_invalid_params_fallback(self, df_and_times):
        df, times = df_and_times
        result, _, name = compute_indicator_result("macd", df, times, 26, 12, 9, None, None)
        assert name == "macd"

    def test_sma(self, df_and_times):
        df, times = df_and_times
        result, headers, name = compute_indicator_result("sma", df, times, 20, 0, 0, None, None)
        assert name == "sma"
        assert headers["X-Indicator-Type"] == "sma"
        assert len(result) > 0

    def test_ema(self, df_and_times):
        df, times = df_and_times
        result, headers, name = compute_indicator_result("ema", df, times, 20, 0, 0, None, None)
        assert name == "ema"
        assert headers["X-Indicator-Type"] == "ema"
        assert len(result) > 0

    def test_ema_negative_period_clamped(self, df_and_times):
        df, times = df_and_times
        result, _, name = compute_indicator_result("ema", df, times, -5, 0, 0, None, None)
        assert name == "ema"

    def test_atr(self, df_and_times):
        df, times = df_and_times
        result, headers, name = compute_indicator_result("atr", df, times, 14, 0, 0, None, None)
        assert name == "atr"
        assert headers["X-Indicator-Type"] == "atr"
        assert len(result) > 0

    def test_bollinger(self, df_and_times):
        df, times = df_and_times
        result, headers, name = compute_indicator_result("bollinger", df, times, 20, 0, 0, 20, 2.0)
        assert name == "bollinger"
        assert "X-Bollinger-Period" in headers
        assert len(result) > 0
        assert "upper" in result[0] and "lower" in result[0]

    def test_bollinger_defaults(self, df_and_times):
        df, times = df_and_times
        result, _, name = compute_indicator_result("boll", df, times, 0, 0, 0, None, None)
        assert name == "bollinger"
        assert len(result) > 0

    def test_donchian(self, df_and_times):
        df, times = df_and_times
        result, headers, name = compute_indicator_result("donchian", df, times, 20, 0, 0, 20, None)
        assert name == "donchian"
        assert "X-Donchian-Period" in headers
        assert len(result) > 0

    def test_donchian_defaults(self, df_and_times):
        df, times = df_and_times
        result, _, name = compute_indicator_result("dc", df, times, 0, 0, 0, None, None)
        assert name == "donchian"

    def test_williams(self, df_and_times):
        df, times = df_and_times
        result, headers, name = compute_indicator_result("williams", df, times, 14, 0, 0, 14, None)
        assert name == "williams"
        assert "X-Williams-Period" in headers
        assert len(result) > 0

    def test_williams_defaults(self, df_and_times):
        df, times = df_and_times
        result, _, name = compute_indicator_result("wr", df, times, 0, 0, 0, None, None)
        assert name == "williams"

    def test_obv_with_volume(self, df_and_times):
        df, times = df_and_times
        result, headers, name = compute_indicator_result("obv", df, times, 0, 0, 0, None, None)
        assert name == "obv"
        assert headers["X-Indicator-Type"] == "obv"
        assert len(result) > 0

    def test_obv_zero_volume(self, ohlcv_zero_volume):
        df = ohlcv_zero_volume
        times = df.index.astype("int64") // 10**9
        result, _, name = compute_indicator_result("obv", df, times, 0, 0, 0, None, None)
        assert name == "obv"

    def test_obv_no_volume(self, ohlcv_no_volume):
        df = ohlcv_no_volume
        times = df.index.astype("int64") // 10**9
        result, _, name = compute_indicator_result("obv", df, times, 0, 0, 0, None, None)
        assert name == "obv"

    def test_unknown_type(self, df_and_times):
        df, times = df_and_times
        result, _, name = compute_indicator_result("xyz_unknown", df, times, 14, 0, 0, None, None)
        assert result == []
        assert name == "xyz_unknown"
