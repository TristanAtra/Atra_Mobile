"""
One-time migration: rename historical_data/ Parquet folders from EODHD symbol format
to Polygon.io format. Safe to run multiple times (skips already-renamed folders).

EODHD -> Polygon folder name mapping:
  AAPL.US/     -> AAPL/
  BRK-B.US/    -> BRK.B/
  USDJPY.FOREX/ -> C_USDJPY/   (colon not valid in folder names, stored as C_USDJPY)
  BTC-USD.CC/  -> X_BTCUSD/

Dry-run (preview):  python scripts/rename_parquet_symbols.py
Apply:              python scripts/rename_parquet_symbols.py --apply
"""

import argparse
import logging
import sys
from pathlib import Path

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

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)


def _new_folder_name(old_name: str) -> str | None:
    """Map EODHD-style folder name to Polygon-style. Returns None if no rename needed."""
    s = old_name.upper()

    if s.endswith(".FOREX"):
        base = s.replace(".FOREX", "")
        return f"C_{base}"

    if s.endswith(".CC"):
        base = s.replace(".CC", "").replace("-", "")
        return f"X_{base}"

    if s.endswith(".US"):
        base = s.replace(".US", "")
        return base.replace("-", ".")

    return None


def main():
    parser = argparse.ArgumentParser(description="Rename EODHD Parquet folders to Polygon format")
    parser.add_argument("--apply", action="store_true", help="Actually rename (default is dry-run)")
    args = parser.parse_args()

    base_dir = Path(settings.HISTORICAL_DATA_DIR)
    if not base_dir.exists():
        log.info("No historical_data/ directory found at %s — nothing to rename.", base_dir)
        return

    renames = []
    for d in sorted(base_dir.iterdir()):
        if not d.is_dir():
            continue
        new_name = _new_folder_name(d.name)
        if new_name and new_name != d.name:
            renames.append((d, base_dir / new_name))

    if not renames:
        log.info("No folders need renaming in %s", base_dir)
        return

    mode = "APPLY" if args.apply else "DRY-RUN"
    log.info("%s: %d folder(s) to rename in %s", mode, len(renames), base_dir)

    for old_path, new_path in renames:
        if new_path.exists():
            log.warning("  SKIP %s -> %s (target already exists)", old_path.name, new_path.name)
            continue
        log.info("  %s -> %s", old_path.name, new_path.name)
        if args.apply:
            old_path.rename(new_path)

    if not args.apply:
        log.info("Dry-run complete. Re-run with --apply to rename.")


if __name__ == "__main__":
    main()
