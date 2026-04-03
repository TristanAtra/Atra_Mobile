"""
src/core/data_cache.py
Shared Data Cache Manager with in-memory and file-based persistence.
Handles caching of market data to avoid redundant API calls.
"""

import logging
import re
import threading
import time
from pathlib import Path

import pandas as pd

from config import settings

logger = logging.getLogger(__name__)


class DataCacheManager:
    """
    Singleton cache manager for market data.
    Provides in-memory caching with file-based persistence.
    """

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        """Singleton pattern - ensures only one instance exists."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        """Initialize cache manager (only once due to singleton)."""
        if self._initialized:
            return

        self._memory_cache = {}  # {cache_key: (dataframe, timestamp)}
        self._failure_cache = {}  # {cache_key: failure_timestamp}
        self._cache_lock = threading.Lock()
        self._cache_dir = Path(settings.CACHE_DIR)
        self._cache_dir.mkdir(exist_ok=True)
        self._ttl_seconds = settings.CACHE_TTL_MINUTES * 60
        self._failure_ttl_seconds = 60  # Negative cache for failures (seconds)
        self._enabled = settings.CACHE_ENABLED

        # Statistics for monitoring
        self._stats = {"hits": 0, "misses": 0, "file_hits": 0, "api_calls": 0}

        self._initialized = True
        logger.info(f"DataCacheManager initialized. Cache TTL: {settings.CACHE_TTL_MINUTES} minutes")

    _CACHE_KEY_RE = re.compile(r"^[A-Za-z0-9_.\-]+$")

    def _get_cache_key(self, symbol: str, timeframe: str) -> str:
        """Generate cache key from symbol and timeframe.

        The result is validated to contain only filename-safe characters
        so it cannot introduce path separators or ``..`` sequences.
        """
        safe_symbol = symbol.replace(":", "_").replace("/", "_").upper()
        safe_timeframe = timeframe.replace(" ", "_").lower()
        key = f"{safe_symbol}_{safe_timeframe}"
        if ".." in key or not self._CACHE_KEY_RE.match(key):
            raise ValueError(f"Unsafe cache key derived from symbol={symbol!r}, timeframe={timeframe!r}")
        return key

    def _get_range_cache_key(self, symbol: str, timeframe: str, from_ts: int, to_ts: int) -> str:
        """Generate cache key for a specific time range."""
        base_key = self._get_cache_key(symbol, timeframe)
        return f"{base_key}_{int(from_ts)}_{int(to_ts)}"

    def _get_cache_file_path(self, cache_key: str) -> Path:
        """Get file path for cache entry.

        Resolves and verifies the path stays within ``_cache_dir``.
        """
        candidate = (self._cache_dir / f"{cache_key}.parquet").resolve()
        base = self._cache_dir.resolve()
        if not str(candidate).startswith(str(base) + "/") and candidate != base:
            raise ValueError(f"Cache path escapes base directory: {candidate}")
        return candidate

    def _is_expired(self, timestamp: float) -> bool:
        """Check if cache entry is expired."""
        if not self._enabled:
            return True
        age_seconds = time.time() - timestamp
        return age_seconds > self._ttl_seconds

    def get_data(self, symbol: str, timeframe: str, fetch_callback) -> pd.DataFrame | None:
        """
        Get data from cache or fetch if missing/expired.

        Args:
            symbol: Trading symbol (e.g., 'USDJPY', 'C:USDJPY')
            timeframe: Timeframe string (e.g., '1 hour', '15 min')
            fetch_callback: Function to call if cache miss/expired: fetch_callback(symbol, timeframe) -> DataFrame

        Returns:
            DataFrame with OHLCV data or None if fetch fails
        """
        cache_key = self._get_cache_key(symbol, timeframe)

        with self._cache_lock:
            # Check in-memory cache first
            if cache_key in self._memory_cache:
                df, timestamp = self._memory_cache[cache_key]
                if not self._is_expired(timestamp):
                    self._stats["hits"] += 1
                    logger.debug(f"Cache HIT (memory): {cache_key}")
                    return df.copy()
                else:
                    # Expired in memory, remove it
                    del self._memory_cache[cache_key]
                    logger.debug(f"Cache EXPIRED (memory): {cache_key}")

            # Check file cache
            cache_file = self._get_cache_file_path(cache_key)
            if cache_file.exists():
                try:
                    # Read metadata and data
                    df = pd.read_parquet(cache_file)

                    # Check if file cache is expired by checking file modification time
                    file_mtime = cache_file.stat().st_mtime
                    if not self._is_expired(file_mtime):
                        # Load into memory cache
                        self._memory_cache[cache_key] = (df, file_mtime)
                        self._stats["file_hits"] += 1
                        logger.info(f"Cache HIT (file): {cache_key}")
                        return df.copy()
                    else:
                        logger.debug(f"Cache EXPIRED (file): {cache_key}")
                        # Delete expired file
                        cache_file.unlink()
                except ImportError:
                    logger.warning(
                        "Parquet support not available. Install pyarrow: pip install pyarrow. File cache disabled."
                    )
                except (OSError, ValueError) as e:
                    logger.warning(f"Error reading cache file {cache_file}: {e}. Deleting corrupted file.")
                    try:
                        cache_file.unlink()
                    except OSError as unlink_err:
                        logger.warning("Failed to delete corrupted cache file %s: %s", cache_file, unlink_err)

            # Negative cache: avoid spamming API after recent failure
            if cache_key in self._failure_cache:
                failure_time = self._failure_cache[cache_key]
                if time.time() - failure_time < self._failure_ttl_seconds:
                    logger.debug(f"Recent failure cached for {cache_key}, skipping fetch")
                    return None
                else:
                    del self._failure_cache[cache_key]

            # Cache miss - fetch from API
            self._stats["misses"] += 1
            logger.info(f"Cache MISS: {cache_key}. Fetching from API...")

            try:
                df = fetch_callback(symbol, timeframe)
                if df is not None and not df.empty:
                    # Store in memory cache
                    current_time = time.time()
                    self._memory_cache[cache_key] = (df, current_time)

                    # Clear failure cache if previously failed
                    self._failure_cache.pop(cache_key, None)

                    # Store in file cache
                    try:
                        df.to_parquet(cache_file, index=True)
                        logger.info(f"Cached data to file: {cache_file}")
                    except ImportError:
                        logger.warning("Parquet support not available. Install pyarrow: pip install pyarrow")
                    except OSError as e:
                        logger.warning(f"Failed to write cache file {cache_file}: {e}")

                    self._stats["api_calls"] += 1
                    return df.copy()
                else:
                    # Record failure to throttle repeated attempts
                    self._failure_cache[cache_key] = time.time()
                    logger.warning(
                        f"Fetch callback returned None/empty for {cache_key}. Caching failure for {self._failure_ttl_seconds}s"
                    )
                    return None
            except Exception:
                self._failure_cache[cache_key] = time.time()
                logger.exception(
                    f"Error fetching data for {cache_key}. Caching failure for {self._failure_ttl_seconds}s"
                )
                return None

    def get_range_data(
        self, symbol: str, timeframe: str, from_ts: int, to_ts: int, fetch_callback
    ) -> pd.DataFrame | None:
        """
        Get data for a specific time range from cache or fetch if missing/expired.

        Args:
            symbol: Trading symbol (e.g., 'USDJPY', 'C:USDJPY')
            timeframe: Timeframe string (e.g., '1 hour', '15 min')
            from_ts: Unix timestamp (seconds) for range start
            to_ts: Unix timestamp (seconds) for range end
            fetch_callback: Function to call on cache miss: fetch_callback(symbol, timeframe, from_ts, to_ts) -> DataFrame

        Returns:
            DataFrame with OHLCV data or None if fetch fails
        """
        cache_key = self._get_range_cache_key(symbol, timeframe, from_ts, to_ts)

        with self._cache_lock:
            # Check in-memory cache first
            if cache_key in self._memory_cache:
                df, timestamp = self._memory_cache[cache_key]
                if not self._is_expired(timestamp):
                    self._stats["hits"] += 1
                    logger.debug(f"Cache HIT (memory): {cache_key}")
                    return df.copy()
                else:
                    # Expired in memory, remove it
                    del self._memory_cache[cache_key]
                    logger.debug(f"Cache EXPIRED (memory): {cache_key}")

            # Check file cache
            cache_file = self._get_cache_file_path(cache_key)
            if cache_file.exists():
                try:
                    df = pd.read_parquet(cache_file)
                    file_mtime = cache_file.stat().st_mtime
                    if not self._is_expired(file_mtime):
                        self._memory_cache[cache_key] = (df, file_mtime)
                        self._stats["file_hits"] += 1
                        logger.info(f"Cache HIT (file): {cache_key}")
                        return df.copy()
                    else:
                        logger.debug(f"Cache EXPIRED (file): {cache_key}")
                        cache_file.unlink()
                except ImportError:
                    logger.warning(
                        "Parquet support not available. Install pyarrow: pip install pyarrow. File cache disabled."
                    )
                except (OSError, ValueError) as e:
                    logger.warning(f"Error reading cache file {cache_file}: {e}. Deleting corrupted file.")
                    try:
                        cache_file.unlink()
                    except OSError as unlink_err:
                        logger.warning("Failed to delete corrupted cache file %s: %s", cache_file, unlink_err)

            # Negative cache: avoid spamming API after recent failure
            if cache_key in self._failure_cache:
                failure_time = self._failure_cache[cache_key]
                if time.time() - failure_time < self._failure_ttl_seconds:
                    logger.debug(f"Recent failure cached for {cache_key}, skipping fetch")
                    return None
                else:
                    del self._failure_cache[cache_key]

            # Cache miss - fetch from API
            self._stats["misses"] += 1
            logger.info(f"Cache MISS: {cache_key}. Fetching from API...")

            try:
                df = fetch_callback(symbol, timeframe, from_ts, to_ts)
                if df is not None and not df.empty:
                    current_time = time.time()
                    self._memory_cache[cache_key] = (df, current_time)

                    # Clear failure cache if previously failed
                    self._failure_cache.pop(cache_key, None)

                    try:
                        df.to_parquet(cache_file, index=True)
                        logger.info(f"Cached data to file: {cache_file}")
                    except ImportError:
                        logger.warning("Parquet support not available. Install pyarrow: pip install pyarrow")
                    except OSError as e:
                        logger.warning(f"Failed to write cache file {cache_file}: {e}")

                    self._stats["api_calls"] += 1
                    return df.copy()
                else:
                    # Record failure to throttle repeated attempts
                    self._failure_cache[cache_key] = time.time()
                    logger.warning(
                        f"Fetch callback returned None/empty for {cache_key}. Caching failure for {self._failure_ttl_seconds}s"
                    )
                    return None
            except Exception:
                self._failure_cache[cache_key] = time.time()
                logger.exception(
                    f"Error fetching data for {cache_key}. Caching failure for {self._failure_ttl_seconds}s"
                )
                return None

    def invalidate_cache(self, symbol: str, timeframe: str) -> bool:
        """
        Manually invalidate cache for a specific symbol/timeframe.

        Returns:
            True if cache was invalidated, False if not found
        """
        cache_key = self._get_cache_key(symbol, timeframe)

        with self._cache_lock:
            removed = False

            # Remove from memory cache
            if cache_key in self._memory_cache:
                del self._memory_cache[cache_key]
                removed = True

            # Remove file cache
            cache_file = self._get_cache_file_path(cache_key)
            if cache_file.exists():
                try:
                    cache_file.unlink()
                    removed = True
                except OSError as e:
                    logger.warning(f"Failed to delete cache file {cache_file}: {e}")

            if removed:
                logger.info(f"Cache invalidated: {cache_key}")

            return removed

    def clear_all_cache(self):
        """Clear all cached data (memory and files)."""
        with self._cache_lock:
            self._memory_cache.clear()

            # Delete all cache files
            try:
                for cache_file in self._cache_dir.glob("*.parquet"):
                    cache_file.unlink()
                logger.info("All cache cleared")
            except OSError as e:
                logger.warning(f"Error clearing cache files: {e}")

    def get_stats(self) -> dict:
        """Get cache statistics for monitoring."""
        with self._cache_lock:
            return {
                "hits": self._stats["hits"],
                "misses": self._stats["misses"],
                "file_hits": self._stats["file_hits"],
                "api_calls": self._stats["api_calls"],
                "memory_entries": len(self._memory_cache),
                "failure_entries": len(self._failure_cache),
                "total_requests": self._stats["hits"] + self._stats["misses"],
                "hit_rate": (self._stats["hits"] / (self._stats["hits"] + self._stats["misses"]) * 100)
                if (self._stats["hits"] + self._stats["misses"]) > 0
                else 0,
            }

    def cleanup_old_files(self, max_age_days: int = 7):
        """
        Clean up cache files older than max_age_days.

        Args:
            max_age_days: Maximum age in days for cache files
        """
        cutoff_time = time.time() - (max_age_days * 24 * 60 * 60)
        cleaned = 0

        try:
            for cache_file in self._cache_dir.glob("*.parquet"):
                if cache_file.stat().st_mtime < cutoff_time:
                    cache_file.unlink()
                    cleaned += 1
            if cleaned > 0:
                logger.info(f"Cleaned up {cleaned} old cache files")
        except OSError as e:
            logger.warning(f"Error during cache cleanup: {e}")
