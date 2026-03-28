"""
Backfill historical OHLCV data from Polygon.io into the configured store (file or Supabase).
Uses HISTORICAL_STORE_BACKEND: "file" -> historical_data/*.parquet, "supabase" -> ohlcv_bars table.
Supports multiple symbols in one run: for each symbol, fetches all timeframes then moves to the next.
Timeframes: 1m, 5m, 15m, 30m, 1h, 4h, 1d, 1w.

Run from Backend directory (set HISTORICAL_STORE_BACKEND=supabase to backfill into Supabase):
  python scripts/backfill_historical.py
or:
  python -m scripts.backfill_historical
"""

import logging
import sys
import time
from pathlib import Path

import pandas as pd

# Ensure Backend is on path when run as script or -m
SCRIPT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPT_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Load .env.local and .env so POLYGON_API_KEY and HISTORICAL_STORE_BACKEND are available
try:
    from dotenv import load_dotenv

    load_dotenv(BACKEND_DIR / ".env.local")
    load_dotenv(BACKEND_DIR / ".env")
except ImportError:
    pass

from config import settings
from src.core.data_provider import DataProvider

# --- Constants ---
SYMBOLS = [
    "PLTR",
    "AMD",
    "MU",
    "NFLX",
    "MSTR",
    "INTC",
    "PYPL",
    "WMT",
    "DIS",
    "XOM",
    "JPM",
    "V",
    "MA",
    "HD",
    "BAC",
    "COST",
    "ORCL",
    "SHOP",
    "CRM",
    "CVX",
    "UNH",
    "IBM",
    "TXN",
    "PEP",
    "MRK",
    "HOOD",
    "RKLB",
    "IREN",
    "PFE",
    "COIN",
]
TIMEFRAMES = ["1m", "5m", "15m", "30m", "1h", "4h", "1d", "1w"]
DAYS = getattr(settings, "HISTORICAL_LOOKBACK_DAYS", 365)
# Polygon returns up to 50k bars per request; chunk 1m into 120-day windows to stay safe
CHUNK_DAYS_1M = 120
DELAY_BETWEEN_CALLS_SEC = 0.5


def _backfill_timeframe(
    provider: DataProvider,
    normalized_symbol: str,
    timeframe: str,
    from_ts: int,
    to_ts: int,
    store,
    log: logging.Logger,
) -> bool:
    """
    Fetch range from Polygon.io (chunked for 1m), merge, dedupe, persist via store.
    Returns True on success, False on failure.
    """
    chunks = []
    if timeframe == "1m":
        t = from_ts
        while t < to_ts:
            chunk_end = min(t + CHUNK_DAYS_1M * 86400, to_ts)
            df = provider._fetch_from_api_range(normalized_symbol, timeframe, t, chunk_end)
            time.sleep(DELAY_BETWEEN_CALLS_SEC)
            if df is not None and not df.empty:
                chunks.append(df)
            t = chunk_end
    else:
        df = provider._fetch_from_api_range(normalized_symbol, timeframe, from_ts, to_ts)
        time.sleep(DELAY_BETWEEN_CALLS_SEC)
        if df is not None and not df.empty:
            chunks.append(df)

    if not chunks:
        log.warning("No data for %s %s", normalized_symbol, timeframe)
        return False

    combined = pd.concat(chunks, axis=0)
    combined = combined[~combined.index.duplicated(keep="last")]
    combined.sort_index(inplace=True)

    store.upsert_bars(normalized_symbol, timeframe, combined)
    store_name = store.stats().get("store", getattr(store, "__name__", "store"))
    log.info("Saved %s %s: %d rows -> %s", normalized_symbol, timeframe, len(combined), store_name)
    return True


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    log = logging.getLogger(__name__)

    from_ts = int(time.time()) - (DAYS * 86400)
    to_ts = int(time.time())
    provider = DataProvider()
    store = provider._store()
    store_info = store.stats()
    store_label = store_info.get("store", "unknown")
    if store_label == "historical_data":
        store_label = "file (historical_data/)"
    elif store_label == "supabase":
        store_label = "Supabase (ohlcv_bars)"

    log.info(
        "Backfill: %d symbols, days=%d, timeframes=%s -> %s",
        len(SYMBOLS),
        DAYS,
        TIMEFRAMES,
        store_label,
    )
    total_ok = 0
    total_files = len(SYMBOLS) * len(TIMEFRAMES)

    for idx, symbol in enumerate(SYMBOLS, start=1):
        symbol = symbol.strip()
        if not symbol:
            continue
        normalized = DataProvider.normalize_symbol(symbol)
        log.info("Symbol %d/%d: %s (normalized=%s)", idx, len(SYMBOLS), symbol, normalized)
        ok_count = 0
        for tf in TIMEFRAMES:
            try:
                if _backfill_timeframe(provider, normalized, tf, from_ts, to_ts, store, log):
                    ok_count += 1
            except Exception as e:
                log.exception("Failed %s %s: %s", normalized, tf, e)
        total_ok += ok_count
        log.info("  %s: %d/%d timeframes", symbol, ok_count, len(TIMEFRAMES))

    log.info("Backfill complete: %d/%d timeframes across %d symbols", total_ok, total_files, len(SYMBOLS))


if __name__ == "__main__":
    main()
