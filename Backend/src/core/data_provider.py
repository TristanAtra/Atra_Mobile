"""
src/core/data_provider.py
Data Provider using Polygon.io API with single persistent store (file or Supabase).
"""

import json
import logging
import re
import threading
import time
from datetime import datetime, timedelta

import pandas as pd
import requests

from config import settings

logger = logging.getLogger(__name__)

POLYGON_BASE_URL = "https://api.polygon.io"


# Store backend: file (Parquet) or supabase (table ohlcv_bars)
def _get_store():
    backend = getattr(settings, "HISTORICAL_STORE_BACKEND", "file")
    if backend == "supabase":
        from src.core import historical_store_supabase as _store

        return _store
    from src.core import historical_store_file as _store

    return _store


class DataProvider:
    """
    Data provider that fetches market data from Polygon.io API.
    All OHLCV reads/writes use the configured persistent store (file or Supabase).
    """

    def __init__(self):
        self.api_key = settings.POLYGON_API_KEY

    def _store(self):
        return _get_store()

    def _tf_key(self, timeframe_str: str) -> str:
        return self._timeframe_file_key(timeframe_str)

    def _ensure_historical_file(self, symbol: str, timeframe_str: str) -> pd.DataFrame | None:
        """
        Ensure historical data exists in store: read and return if present; otherwise bootstrap from API and write.
        When store has data, starts background tail refresh.
        """
        normalized_symbol = DataProvider.normalize_symbol(symbol)
        tf_key = self._tf_key(timeframe_str)
        store = self._store()
        df = store.read(normalized_symbol, tf_key)
        if df is not None and not df.empty:
            thread = threading.Thread(
                target=self._refresh_historical_tail,
                args=(normalized_symbol, timeframe_str),
                daemon=True,
            )
            thread.start()
            return df.copy()
        # Bootstrap: fetch from API, write to store, return
        df = self._fetch_from_api(normalized_symbol, timeframe_str)
        if df is None or df.empty:
            return None
        store.upsert_bars(normalized_symbol, tf_key, df)
        logger.info("Bootstrapped historical store: %s %s (%d rows)", normalized_symbol, timeframe_str, len(df))
        return df

    def fetch_data(self, symbol: str, timeframe_str: str) -> pd.DataFrame | None:
        """
        Fetches data from the single store (historical_data/). Bootstraps from API if missing.

        Args:
            symbol: Trading symbol (e.g., 'USDJPY', 'AAPL')
            timeframe_str: Timeframe string (e.g., '1 hour', '15 min')

        Returns:
            DataFrame with OHLCV data indexed by timestamp, or None if fetch fails
        """
        normalized_symbol = DataProvider.normalize_symbol(symbol)
        if normalized_symbol != symbol:
            logger.info(f"Symbol normalized: '{symbol}' -> '{normalized_symbol}'")
        return self._ensure_historical_file(symbol, timeframe_str)

    def get_data_stale_first(self, symbol: str, timeframe_str: str) -> pd.DataFrame | None:
        """
        Serve from persistent store first (stale-first), then refresh tail in background.
        If no data exists or read fails, falls back to bootstrap.
        Set HISTORICAL_STALE_FIRST_ENABLED=false to disable (use fetch_data only).

        Args:
            symbol: Trading symbol (e.g., 'AAPL')
            timeframe_str: Timeframe string (e.g., '1h', '1 hour')

        Returns:
            DataFrame with OHLCV data indexed by timestamp, or None if fetch fails
        """
        if not getattr(settings, "HISTORICAL_STALE_FIRST_ENABLED", True):
            return self.fetch_data(symbol, timeframe_str)
        normalized_symbol = DataProvider.normalize_symbol(symbol)
        tf_key = self._tf_key(timeframe_str)
        store = self._store()
        df = store.read(normalized_symbol, tf_key)
        if df is None or df.empty:
            return self._ensure_historical_file(symbol, timeframe_str)
        thread = threading.Thread(
            target=self._refresh_historical_tail,
            args=(normalized_symbol, timeframe_str),
            daemon=True,
        )
        thread.start()
        return df.copy()

    def _safe_symbol(self, symbol: str) -> str:
        """Symbol safe for use as a folder name (matches backfill_historical)."""
        return symbol.replace(":", "_").replace("/", "_").upper()

    def _timeframe_file_key(self, timeframe_str: str) -> str:
        """Canonical file key for timeframe: 1m, 5m, 15m, 30m, 1h, 4h, 1d, 1w (matches backfill)."""
        mult, span = self._parse_timeframe(timeframe_str)
        if span == "minute":
            req = f"{mult}m"
        elif span == "hour":
            req = f"{mult}h"
        elif span == "day":
            req = f"{mult}d"
        else:
            req = f"{mult}w"
        canonical = ("1m", "5m", "15m", "30m", "1h", "4h", "1d", "1w")
        return req if req in canonical else "1h"

    def _refresh_historical_tail(self, normalized_symbol: str, timeframe_str: str) -> None:
        """
        Background: load from store, fetch from last bar to now, merge, save to store.
        Called in a daemon thread; does not block.
        """
        try:
            tf_key = self._tf_key(timeframe_str)
            store = self._store()
            df = store.read(normalized_symbol, tf_key)
            if df is None or df.empty:
                return
            last_ts = int(df.index.max().timestamp())
            to_ts = int(time.time())
            _, _, _, sec_per_bar = self._polygon_plan(timeframe_str)
            if (to_ts - last_ts) < sec_per_bar:
                return
            new_df = self._fetch_from_api_range(normalized_symbol, timeframe_str, last_ts, to_ts)
            if new_df is None or new_df.empty:
                return
            store.upsert_bars(normalized_symbol, tf_key, new_df)
            logger.info("Refreshed historical tail: %s %s (%d new rows)", normalized_symbol, timeframe_str, len(new_df))
        except Exception:
            logger.exception("Background refresh failed for %s %s", normalized_symbol, timeframe_str)

    def fetch_data_range(
        self,
        symbol: str,
        timeframe_str: str,
        from_timestamp: int | None = None,
        to_timestamp: int | None = None,
        max_lookback_days_override: int | None = None,
    ) -> pd.DataFrame | None:
        """
        Fetch data for a specific time range from the single store (historical_data/).
        Reads from Parquet and slices; fetches from API and merges if file missing or range not covered.

        Args:
            symbol: Trading symbol (e.g., 'USDJPY', 'C:USDJPY', 'AAPL')
            timeframe_str: Timeframe string (e.g., '1 hour', '15 min')
            from_timestamp: Unix timestamp in seconds for range start
            to_timestamp: Unix timestamp in seconds for range end
            max_lookback_days_override: If set, use this instead of _get_max_lookback_days for range cap (e.g. for S/R full chart).

        Returns:
            DataFrame with OHLCV data indexed by timestamp, or None if fetch fails
        """
        if not symbol or not timeframe_str:
            logger.error("Symbol and timeframe are required")
            return None

        normalized_symbol = DataProvider.normalize_symbol(symbol)
        if normalized_symbol != symbol:
            logger.info(f"Symbol normalized: '{symbol}' -> '{normalized_symbol}'")

        if from_timestamp is None and to_timestamp is None:
            return self.fetch_data(normalized_symbol, timeframe_str)

        try:
            to_ts = int(to_timestamp) if to_timestamp is not None else int(datetime.now().timestamp())
            if to_ts > 10**12:
                to_ts = to_ts // 1000

            if from_timestamp is not None:
                from_ts = int(from_timestamp)
                if from_ts > 10**12:
                    from_ts = from_ts // 1000
            else:
                from_ts = int(
                    (
                        datetime.fromtimestamp(to_ts) - timedelta(days=self._get_max_lookback_days(timeframe_str))
                    ).timestamp()
                )
        except (ValueError, OSError, TypeError) as e:
            logger.error(f"Invalid timestamp range: from={from_timestamp}, to={to_timestamp}: {e}")
            return None

        if from_ts > to_ts:
            logger.warning(f"Range start after end, swapping: from={from_ts}, to={to_ts}")
            from_ts, to_ts = to_ts, from_ts

        max_days = (
            max_lookback_days_override
            if max_lookback_days_override is not None
            else self._get_max_lookback_days(timeframe_str)
        )
        max_span_seconds = max_days * 86400
        if to_ts - from_ts > max_span_seconds:
            from_ts = to_ts - max_span_seconds
            logger.info(f"Range capped to {max_days} days for {timeframe_str}")

        tf_key = self._tf_key(timeframe_str)
        store = self._store()
        from_dt = pd.to_datetime(from_ts, unit="s", utc=True)
        to_dt = pd.to_datetime(to_ts, unit="s", utc=True)
        df_existing = store.read_range(normalized_symbol, tf_key, from_ts, to_ts)
        if df_existing is not None and not df_existing.empty:
            if len(df_existing) > 0 and (df_existing.index.min() <= from_dt and df_existing.index.max() >= to_dt):
                return df_existing
        # Missing or range not fully covered: fetch from API, merge into store, return slice
        new_df = self._fetch_from_api_range(normalized_symbol, timeframe_str, from_ts, to_ts)
        if new_df is None or new_df.empty:
            if df_existing is not None and not df_existing.empty:
                return df_existing
            return None
        store.upsert_bars(normalized_symbol, tf_key, new_df)
        slice_df = store.read_range(normalized_symbol, tf_key, from_ts, to_ts)
        return slice_df if slice_df is not None and not slice_df.empty else new_df

    def fetch_historical_data(
        self, symbol: str, timeframe_str: str, to_timestamp: int | float, limit: int = 1000
    ) -> pd.DataFrame | None:
        """
        Fetch historical data chunk ending at specific timestamp (for pagination).
        Reads from single store first; fetches from API and merges if file missing or insufficient.

        Args:
            symbol: Trading symbol (e.g., 'USDJPY', 'C:USDJPY', 'AAPL')
            timeframe_str: Timeframe string (e.g., '1 hour', '15 min')
            to_timestamp: Unix timestamp in seconds - fetch data ending before this time
            limit: Maximum number of bars to fetch (default: 1000, max: 50000)

        Returns:
            DataFrame with OHLCV data indexed by timestamp, or None if fetch fails
        """
        if not symbol or not timeframe_str:
            logger.error("Symbol and timeframe are required")
            return None

        if to_timestamp is None or not isinstance(to_timestamp, (int, float)):
            logger.error(f"Invalid to_timestamp: {to_timestamp}")
            return None

        limit = int(limit)
        if limit < 1:
            limit = 1000
        elif limit > 50000:
            limit = 50000

        symbol = DataProvider.normalize_symbol(symbol)
        tf_key = self._tf_key(timeframe_str)
        store = self._store()
        to_dt = pd.to_datetime(to_timestamp, unit="s", utc=True)
        subset = store.read_tail(symbol, tf_key, int(to_timestamp), limit)
        if (
            subset is not None
            and not subset.empty
            and (len(subset) >= limit or (len(subset) > 0 and subset.index.min() <= to_dt))
        ):
            return subset
        # Fetch chunk from API, merge into store, return
        multiplier, timespan, resample_rule, seconds_per_bar = self._polygon_plan(timeframe_str)
        try:
            to_dt_py = datetime.fromtimestamp(to_timestamp)
        except (ValueError, OSError) as e:
            logger.error(f"Invalid timestamp {to_timestamp}: {e}")
            return None
        safety_factor = 1.5
        days_back = (limit * seconds_per_bar) / 86400 * safety_factor
        if seconds_per_bar <= 3600:
            days_back = max(1, min(days_back, 30))
        elif seconds_per_bar <= 86400:
            days_back = max(1, min(days_back, 365 * 2))
        else:
            days_back = max(7, min(days_back, 365 * 10))
        days_back = max(1, int(days_back))
        from_dt = to_dt_py - timedelta(days=days_back)
        logger.info(
            f"Fetching historical data: {symbol} {timeframe_str} to={to_dt_py.strftime('%Y-%m-%d')} limit={limit} (days_back={days_back})"
        )
        try:
            data = self._fetch_polygon_data(symbol, multiplier, timespan, from_dt, to_dt_py)
            if data is None or len(data) == 0:
                logger.warning(
                    f"No data returned for {symbol} {timeframe_str} ending at {to_dt_py.strftime('%Y-%m-%d')}"
                )
                return None
            df = pd.DataFrame(data)
            df["timestamp"] = pd.to_datetime(df["timestamp"], unit="s", utc=True)
            df.set_index("timestamp", inplace=True)
            df = df[["open", "high", "low", "close", "volume"]].astype(float)
            df = self._fill_null_ohlc_with_neighbor_mean(df)
            df = df.fillna(0)
            if resample_rule:
                df = self._resample_ohlcv(df, resample_rule)
            df.sort_index(inplace=True)
            if len(df) > limit:
                df = df.tail(limit)
            store.upsert_bars(symbol, tf_key, df)
            logger.info(f"Successfully fetched {len(df)} bars for {symbol} {timeframe_str}")
            return df
        except (requests.RequestException, ConnectionError, TimeoutError) as e:
            logger.error(f"Network error fetching historical data: {e}")
            return None
        except (ValueError, KeyError) as e:
            logger.error(f"Data processing error fetching historical data: {e}")
            return None

    def _fetch_from_api_range(
        self, symbol: str, timeframe_str: str, from_timestamp: int, to_timestamp: int
    ) -> pd.DataFrame | None:
        """
        Fetch data from Polygon.io API for a specific time range.

        Args:
            symbol: Trading symbol (already normalized)
            timeframe_str: Timeframe string (e.g., '1 hour', '15 min')
            from_timestamp: Unix timestamp (seconds) for range start
            to_timestamp: Unix timestamp (seconds) for range end

        Returns:
            DataFrame with OHLCV data indexed by timestamp, or None if fetch fails
        """
        multiplier, timespan, resample_rule, _seconds_per_bar = self._polygon_plan(timeframe_str)

        try:
            from_dt = datetime.fromtimestamp(from_timestamp)
            to_dt = datetime.fromtimestamp(to_timestamp)
        except (ValueError, OSError) as e:
            logger.error(f"Invalid timestamp range {from_timestamp} - {to_timestamp}: {e}")
            return None

        if from_dt > to_dt:
            from_dt, to_dt = to_dt, from_dt

        logger.info(
            "Fetching range data from Polygon API: %s %s from=%s to=%s",
            symbol,
            timeframe_str,
            from_dt.strftime("%Y-%m-%d"),
            to_dt.strftime("%Y-%m-%d"),
        )

        try:
            data = self._fetch_polygon_data(symbol, multiplier, timespan, from_dt, to_dt)

            if data is None or len(data) == 0:
                logger.warning(f"No data returned from Polygon API for {symbol} {timeframe_str}")
                return None

            df = pd.DataFrame(data)
            df["timestamp"] = pd.to_datetime(df["timestamp"], unit="s", utc=True)
            df.set_index("timestamp", inplace=True)
            df = df[["open", "high", "low", "close", "volume"]].astype(float)
            df = self._fill_null_ohlc_with_neighbor_mean(df)
            df = df.fillna(0)
            df.sort_index(inplace=True)
            df = df[~df.index.duplicated(keep="last")]

            if resample_rule:
                df = self._resample_ohlcv(df, resample_rule)

            df = df[(df.index >= pd.to_datetime(from_dt, utc=True)) & (df.index <= pd.to_datetime(to_dt, utc=True))]

            logger.info(f"Successfully fetched {len(df)} bars for {symbol} {timeframe_str}")
            return df
        except (requests.RequestException, ConnectionError, TimeoutError) as e:
            logger.error(f"Network error processing API range data: {e}")
            return None
        except (ValueError, KeyError) as e:
            logger.error(f"Data processing error in API range fetch: {e}")
            return None

    def _fetch_from_api(self, symbol: str, timeframe_str: str) -> pd.DataFrame | None:
        """
        Fetch data from Polygon.io API (bootstrap / cache miss).

        Args:
            symbol: Trading symbol (e.g., 'AAPL', 'C:USDJPY')
            timeframe_str: Timeframe string (e.g., '1 hour', '15 min')

        Returns:
            DataFrame with OHLCV data indexed by timestamp, or None if fetch fails
        """
        multiplier, timespan, resample_rule, _seconds_per_bar = self._polygon_plan(timeframe_str)

        lookback_days = self._get_max_lookback_days(timeframe_str)
        to_date = datetime.now()
        from_date = to_date - timedelta(days=lookback_days)

        logger.info("Fetching data from Polygon API: %s %s (lookback: %d days)", symbol, timeframe_str, lookback_days)

        try:
            data = self._fetch_polygon_data(symbol, multiplier, timespan, from_date, to_date)

            if data is None or len(data) == 0:
                logger.warning(f"No data returned from Polygon API for {symbol} {timeframe_str}")
                return None

            df = pd.DataFrame(data)
            df["timestamp"] = pd.to_datetime(df["timestamp"], unit="s", utc=True)
            df.set_index("timestamp", inplace=True)
            df = df[["open", "high", "low", "close", "volume"]].astype(float)
            df = self._fill_null_ohlc_with_neighbor_mean(df)
            df = df.fillna(0)
            df.sort_index(inplace=True)

            if resample_rule:
                df = self._resample_ohlcv(df, resample_rule)

            logger.info(f"Successfully fetched {len(df)} bars for {symbol} {timeframe_str}")
            return df
        except (requests.RequestException, ConnectionError, TimeoutError) as e:
            logger.error(f"Network error processing API dataframe: {e}")
            return None
        except (ValueError, KeyError) as e:
            logger.error(f"Data processing error in API fetch: {e}")
            return None

    def _fetch_polygon_data(
        self, symbol: str, multiplier: int, timespan: str, from_dt: datetime, to_dt: datetime
    ) -> list[dict] | None:
        """
        Fetch OHLCV data from Polygon.io Aggregates (Bars) endpoint.
        Handles pagination via next_url and retries on rate limits.
        Split adjustment is handled server-side via adjusted=true.

        Args:
            symbol: Normalized Polygon symbol (e.g., 'AAPL', 'C:USDJPY', 'X:BTCUSD')
            multiplier: Size of timespan multiplier (e.g., 1, 5, 15)
            timespan: Timespan unit ('minute', 'hour', 'day', 'week')
            from_dt: Start datetime
            to_dt: End datetime

        Returns:
            List of dicts with timestamp (seconds), open, high, low, close, volume — or None on error
        """
        max_retries = 3
        from_str = from_dt.strftime("%Y-%m-%d")
        to_str = to_dt.strftime("%Y-%m-%d")

        url = f"{POLYGON_BASE_URL}/v2/aggs/ticker/{symbol}/range/{multiplier}/{timespan}/{from_str}/{to_str}"
        params = {
            "adjusted": "true",
            "sort": "asc",
            "limit": 50000,
            "apiKey": self.api_key,
        }

        for attempt in range(max_retries):
            try:
                response = requests.get(url, params=params, timeout=30)

                if response.status_code == 429:
                    if attempt < max_retries - 1:
                        wait_time = 15 * (attempt + 1)
                        logger.warning("Rate limit hit. Waiting %ds... (%d/%d)", wait_time, attempt + 1, max_retries)
                        time.sleep(wait_time)
                        continue
                    else:
                        logger.error("Max retries exceeded for rate limit.")
                        return None

                if response.status_code == 403:
                    logger.warning(
                        "403 Forbidden for %s %d%s. Check Polygon.io plan/entitlements.", symbol, multiplier, timespan
                    )
                    return None

                response.raise_for_status()
                body = response.json()

                if body.get("status") in ("ERROR", "NOT_FOUND"):
                    logger.warning("Polygon API error for %s: %s", symbol, body.get("error", body.get("message", "")))
                    return None

                all_results = body.get("results") or []
                if not all_results:
                    return None

                # Follow pagination (next_url) for large result sets
                next_url = body.get("next_url")
                while next_url:
                    sep = "&" if "?" in next_url else "?"
                    paginated_url = f"{next_url}{sep}apiKey={self.api_key}"
                    page_resp = requests.get(paginated_url, timeout=30)
                    if page_resp.status_code != 200:
                        break
                    page_body = page_resp.json()
                    page_results = page_body.get("results")
                    if not page_results:
                        break
                    all_results.extend(page_results)
                    next_url = page_body.get("next_url")

                def _safe_float(val):
                    if val is None:
                        return None
                    try:
                        return float(val)
                    except (TypeError, ValueError):
                        return None

                result = []
                for item in all_results:
                    t = item.get("t")
                    if t is None:
                        continue
                    result.append(
                        {
                            "timestamp": int(t) // 1000,
                            "open": _safe_float(item.get("o")),
                            "high": _safe_float(item.get("h")),
                            "low": _safe_float(item.get("l")),
                            "close": _safe_float(item.get("c")),
                            "volume": _safe_float(item.get("v")) or 0.0,
                        }
                    )

                return result if result else None

            except requests.exceptions.RequestException as e:
                error_str = str(e).lower()
                if "429" in error_str or "too many requests" in error_str:
                    if attempt < max_retries - 1:
                        wait_time = 15 * (attempt + 1)
                        logger.warning("Rate limit hit. Waiting %ds... (%d/%d)", wait_time, attempt + 1, max_retries)
                        time.sleep(wait_time)
                        continue
                    else:
                        logger.error("Max retries exceeded for rate limit.")
                        return None
                else:
                    logger.error("Error fetching from Polygon API: %s", e)
                    if attempt == max_retries - 1:
                        return None
                    time.sleep(2)
            except (json.JSONDecodeError, ValueError, KeyError, TypeError) as e:
                logger.error("Unexpected error fetching from Polygon API: %s", e)
                if attempt == max_retries - 1:
                    return None
                time.sleep(2)

        return None

    # Currencies recognized for forex pair detection
    _FOREX_CURRENCIES = frozenset(
        [
            "USD",
            "EUR",
            "GBP",
            "JPY",
            "AUD",
            "CAD",
            "CHF",
            "NZD",
            "SEK",
            "NOK",
            "DKK",
            "SGD",
            "HKD",
            "MXN",
            "ZAR",
            "TRY",
        ]
    )
    # Known crypto base codes for auto-detection
    _CRYPTO_BASES = frozenset(
        [
            "BTC",
            "ETH",
            "USDT",
            "USDC",
            "BNB",
            "XRP",
            "ADA",
            "DOGE",
            "SOL",
            "TRX",
            "DOT",
            "MATIC",
            "LTC",
            "BCH",
            "XLM",
            "UNI",
            "AVAX",
            "LINK",
            "ETC",
            "ATOM",
            "ICP",
            "ALGO",
            "NEAR",
            "APT",
            "FIL",
            "HBAR",
        ]
    )
    _CRYPTO_QUOTES = ("USDT", "USDC", "USD", "BTC", "ETH", "EUR")

    @staticmethod
    def normalize_symbol(symbol: str) -> str:
        """
        Normalize symbol to Polygon.io API format.

        Polygon.io formats:
        - Stocks: AAPL (plain ticker, no exchange suffix)
        - Share-class stocks: BRK.B (dot notation per SIP standard)
        - Forex: C:USDJPY (C: prefix + currency pair)
        - Crypto: X:BTCUSD (X: prefix + pair without separator)

        Accepts various user inputs and legacy EODHD formats:
        - 'AAPL', 'AAPL.US'       -> 'AAPL'
        - 'BRK.B', 'BRK-B', 'BRK-B.US' -> 'BRK.B'
        - 'USDJPY', 'C:USDJPY', 'USDJPY.FOREX' -> 'C:USDJPY'
        - 'BTC-USD', 'X:BTCUSD', 'BTC-USD.CC'  -> 'X:BTCUSD'

        Args:
            symbol: User input symbol

        Returns:
            Normalized symbol for Polygon.io API
        """
        if not symbol:
            return symbol

        symbol = symbol.strip().upper()

        # Already has Polygon prefix — validate and return
        if symbol.startswith("C:"):
            return symbol
        if symbol.startswith("X:"):
            return symbol

        # Strip legacy EODHD exchange suffixes
        if "." in symbol:
            base, suffix = symbol.rsplit(".", 1)
            if suffix in ("US", "NYSE", "NASDAQ"):
                # e.g. AAPL.US -> AAPL, BRK-B.US -> BRK-B (hyphen handled below)
                symbol = base
            elif suffix == "FOREX":
                # e.g. USDJPY.FOREX -> C:USDJPY
                return f"C:{base}"
            elif suffix == "CC":
                # e.g. BTC-USD.CC -> X:BTCUSD
                return f"X:{base.replace('-', '')}"
            elif len(suffix) == 1 and suffix.isalpha():
                # Share-class with dot: BRK.B -> keep as-is (Polygon native format)
                return symbol

        # Convert EODHD-style hyphenated share class: BRK-B -> BRK.B
        if "-" in symbol:
            parts = symbol.split("-", 1)
            if len(parts) == 2 and len(parts[1]) == 1 and parts[1].isalpha():
                return f"{parts[0]}.{parts[1]}"
            # Could be crypto with dash: BTC-USD -> X:BTCUSD
            joined = symbol.replace("-", "")
            for quote in DataProvider._CRYPTO_QUOTES:
                if joined.endswith(quote) and len(joined) > len(quote):
                    return f"X:{joined}"

        # Detect crypto without separator (before forex — BTCUSD is 6 alpha chars too)
        if len(symbol) >= 5 and symbol.isalpha():
            for quote in DataProvider._CRYPTO_QUOTES:
                if symbol.endswith(quote) and len(symbol) > len(quote):
                    base_code = symbol[: -len(quote)]
                    if base_code in DataProvider._CRYPTO_BASES:
                        return f"X:{symbol}"

        # Detect forex: exactly 6 alpha chars with known currency codes
        if len(symbol) == 6 and symbol.isalpha():
            base_ccy = symbol[:3]
            quote_ccy = symbol[3:]
            if base_ccy in DataProvider._FOREX_CURRENCIES or quote_ccy in DataProvider._FOREX_CURRENCIES:
                return f"C:{symbol}"

        # Stocks: plain ticker (1-5 alphanumeric chars, or with dot for share class)
        if 1 <= len(symbol) <= 5 and (symbol.isalnum() or "." in symbol):
            return symbol

        return symbol

    def _parse_timeframe(self, tf_str: str) -> tuple[int, str]:
        """
        Parse timeframe string into a numeric (multiplier, timespan) tuple for internal math.

        Supported by app: 1m, 5m, 15m, 30m, 1h, 4h, 1d, 1w (plus loose variants like '15 min', '1 hour').
        Returns:
            (multiplier:int, timespan:str) where timespan in {'minute','hour','day','week'}
        """
        s = (tf_str or "").strip().lower()
        if not s:
            return 1, "hour"

        # Normalize common compact forms (e.g. '15m', '1h', '1d', '1w')
        m = re.fullmatch(r"(\d+)\s*([mhdw])", s)
        if m:
            mult = int(m.group(1))
            unit = m.group(2)
            if unit == "m":
                return mult, "minute"
            if unit == "h":
                return mult, "hour"
            if unit == "d":
                return mult, "day"
            return mult, "week"

        # Wordy forms
        digits = re.findall(r"\d+", s)
        mult = int(digits[0]) if digits else 1
        if "min" in s:
            return mult, "minute"
        if "hour" in s or "hr" in s:
            return mult, "hour"
        if "week" in s or s.endswith("w"):
            return mult, "week"
        if "day" in s or s.endswith("d"):
            return mult, "day"
        return 1, "hour"

    def _polygon_plan(self, timeframe_str: str) -> tuple[int, str, str | None, int]:
        """
        Map requested timeframe to Polygon.io Aggregates parameters.

        Polygon supports arbitrary (multiplier, timespan) natively, so resampling
        is only needed for non-standard edge cases.

        Returns:
            (multiplier, timespan, resample_rule, seconds_per_requested_bar)
        """
        mult, span = self._parse_timeframe(timeframe_str)
        if span == "minute":
            return mult, "minute", None, mult * 60
        if span == "hour":
            return mult, "hour", None, mult * 3600
        if span == "day":
            return mult, "day", None, mult * 86400
        return mult, "week", None, mult * 7 * 86400

    def _get_max_lookback_days(self, timeframe_str: str) -> int:
        """
        Return max lookback days for a timeframe to keep payloads manageable.
        1m=10, 5m=30, 15m=60, 30m=90, rest (1h, 4h, 1d, 1w)=120.
        """
        tf_key = self._tf_key(timeframe_str)
        limits = {"1m": 10, "5m": 30, "15m": 60, "30m": 90}
        return limits.get(tf_key, 120)

    @staticmethod
    def _fill_null_ohlc_with_neighbor_mean(df: pd.DataFrame) -> pd.DataFrame:
        """
        Replace NaN or 0 in open/high/low/close with the mean of the previous and next bar.
        First bar: use next bar only; last bar: use previous only; single row: leave as-is.
        Consecutive nulls are filled left-to-right so already-filled neighbors are used.
        Treats 0 as invalid so bars with zero low/high/open/close get mean of neighbors.
        """
        if df is None or df.empty or len(df) < 2:
            return df
        ohlc = ["open", "high", "low", "close"]
        missing = [c for c in ohlc if c not in df.columns]
        if missing:
            return df
        df = df.copy()
        n = len(df)
        for col in ohlc:
            arr = df[col].values.astype(float)
            for i in range(n):
                val = arr[i]
                if not pd.isna(val) and val != 0:
                    continue
                prev = arr[i - 1] if i > 0 else float("nan")
                next_ = arr[i + 1] if i < n - 1 else float("nan")
                prev_ok = not pd.isna(prev) and prev != 0
                next_ok = not pd.isna(next_) and next_ != 0
                if prev_ok and next_ok:
                    arr[i] = (float(prev) + float(next_)) / 2.0
                elif prev_ok:
                    arr[i] = float(prev)
                elif next_ok:
                    arr[i] = float(next_)
            df[col] = arr
        return df

    def _resample_ohlcv(self, df: pd.DataFrame, rule: str) -> pd.DataFrame:
        """
        Resample an OHLCV dataframe to a new timeframe rule.
        """
        if df is None or df.empty:
            return df
        if not isinstance(df.index, pd.DatetimeIndex):
            raise ValueError("Expected DatetimeIndex for resampling")
        df = df.sort_index()
        agg = {
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last",
            "volume": "sum",
        }
        out = df.resample(rule, label="right", closed="right").agg(agg).dropna(subset=["open", "high", "low", "close"])
        return out

    def invalidate_cache(self, symbol: str, timeframe_str: str) -> bool:
        """
        Invalidate stored data for a symbol/timeframe (delete from store).
        Next request will re-bootstrap from API.

        Args:
            symbol: Trading symbol
            timeframe_str: Timeframe string

        Returns:
            True if store had data and was cleared, False otherwise
        """
        normalized_symbol = DataProvider.normalize_symbol(symbol)
        tf_key = self._tf_key(timeframe_str)
        store = self._store()
        had = store.has_data(normalized_symbol, tf_key)
        store.delete(normalized_symbol, tf_key)
        if had:
            logger.info("Invalidated historical store: %s %s", normalized_symbol, tf_key)
        return had

    def get_cache_stats(self) -> dict:
        """Return store info for monitoring (file or Supabase)."""
        return self._store().stats()
