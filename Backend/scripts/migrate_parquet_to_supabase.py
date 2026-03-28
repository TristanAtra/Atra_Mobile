"""
One-time migration: copy existing Parquet files from historical_data/ to Supabase ohlcv_bars.
Use this if you have local Parquet data and want to populate Supabase without re-fetching from the API.

Requires: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY in .env.local or .env.
Run from Backend directory:
  python scripts/migrate_parquet_to_supabase.py
"""

import logging
import sys
from pathlib import Path

import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPT_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

try:
    from dotenv import load_dotenv

    load_dotenv(BACKEND_DIR / ".env.local")
    load_dotenv(BACKEND_DIR / ".env")
except ImportError:
    pass

from config import settings
from src.core import historical_store_supabase as supabase_store

OHLCV_COLUMNS = ["open", "high", "low", "close", "volume"]


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    log = logging.getLogger(__name__)

    base = Path(settings.HISTORICAL_DATA_DIR)
    if not base.exists():
        log.warning("Directory %s does not exist; nothing to migrate.", base)
        return

    # Quick check that Supabase is configured
    if not (getattr(settings, "SUPABASE_URL", "") and getattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "")):
        log.error("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set. Aborting.")
        sys.exit(1)

    total_files = 0
    total_rows = 0
    errors = 0

    for symbol_dir in sorted(base.iterdir()):
        if not symbol_dir.is_dir():
            continue
        symbol = symbol_dir.name  # e.g. AAPL.US (safe form used as folder name)
        for path in sorted(symbol_dir.glob("*.parquet")):
            timeframe = path.stem  # e.g. 1h, 1d
            if timeframe not in ("1m", "5m", "15m", "30m", "1h", "4h", "1d", "1w"):
                log.debug("Skipping %s (non-canonical timeframe)", path)
                continue
            try:
                df = pd.read_parquet(path)
                if df is None or df.empty:
                    log.debug("Empty %s", path)
                    continue
                if not all(c in df.columns for c in OHLCV_COLUMNS):
                    log.warning("Missing OHLCV columns in %s", path)
                    errors += 1
                    continue
                supabase_store.upsert_bars(symbol, timeframe, df[OHLCV_COLUMNS].astype(float))
                total_files += 1
                total_rows += len(df)
                log.info("Migrated %s %s: %d rows", symbol, timeframe, len(df))
            except Exception as e:
                log.exception("Failed %s: %s", path, e)
                errors += 1

    log.info("Migration complete: %d files, %d rows, %d errors", total_files, total_rows, errors)


if __name__ == "__main__":
    main()
