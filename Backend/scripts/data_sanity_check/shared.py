"""
Shared constants and helpers for all data sanity check fetchers.
Ensures identical test matrix, date ranges, and naming across IBKR / EODHD / FMP.
"""

import logging
from datetime import datetime, timedelta
from pathlib import Path

# --- Paths -------------------------------------------------------------------

SCRIPT_DIR = Path(__file__).resolve().parent
REF_DATA_DIR = SCRIPT_DIR / "reference_data"

# --- Env loading (mirrors api.py) -------------------------------------------


def load_env():
    """Load .env.local and .env from Backend/ root, same as api.py."""
    try:
        from dotenv import load_dotenv

        backend_dir = SCRIPT_DIR.parent.parent  # Backend/
        load_dotenv(backend_dir / ".env.local")
        load_dotenv(backend_dir / ".env")
    except ImportError:
        pass


# --- Date range (shared across all fetchers) ---------------------------------

# "now" is captured once so all fetchers use the exact same window.
_NOW = datetime.utcnow()


def date_range_for_duration(duration_str: str) -> tuple[datetime, datetime]:
    """
    Convert an IBKR-style duration string ('120 D', '30 D', '10 D', '5 D')
    into (from_dt, to_dt) using a shared "now".
    """
    parts = duration_str.strip().split()
    amount = int(parts[0])
    unit = parts[1].upper()
    if unit == "D":
        delta = timedelta(days=amount)
    elif unit == "W":
        delta = timedelta(weeks=amount)
    elif unit == "M":
        delta = timedelta(days=amount * 30)
    elif unit == "Y":
        delta = timedelta(days=amount * 365)
    else:
        delta = timedelta(days=amount)
    return (_NOW - delta, _NOW)


# --- Test matrix (single source of truth) ------------------------------------

# Timeframe tuples: (bar_size_label, ibkr_duration, what_to_show)
# bar_size_label is a canonical key used across all fetchers for file naming.
DAILY = ("1day", "120 D", "ADJUSTED_LAST")
DAILY_RAW = ("1day", "120 D", "TRADES")  # unadjusted
HOURLY = ("1hour", "30 D", "ADJUSTED_LAST")
FIVEMIN = ("5min", "10 D", "ADJUSTED_LAST")
ONEMIN = ("1min", "5 D", "ADJUSTED_LAST")

STOCK_TEST_MATRIX = [
    {"sym": "AAPL", "tag": "baseline_liquid", "tf": [DAILY, HOURLY, FIVEMIN, ONEMIN]},
    {"sym": "MSFT", "tag": "baseline_liquid_2", "tf": [DAILY]},
    {"sym": "TSLA", "tag": "high_volatility", "tf": [DAILY, HOURLY, FIVEMIN]},
    {"sym": "BRK B", "tag": "share_class_dot", "tf": [DAILY, HOURLY]},
    {"sym": "NVDA", "tag": "recent_split", "tf": [DAILY, DAILY_RAW]},
    {"sym": "AMZN", "tag": "older_split", "tf": [DAILY, DAILY_RAW]},
    {"sym": "GE", "tag": "reverse_split", "tf": [DAILY, DAILY_RAW]},
    {"sym": "T", "tag": "high_dividend", "tf": [DAILY, DAILY_RAW]},
    {"sym": "SPY", "tag": "etf_reference", "tf": [DAILY, HOURLY]},
    {"sym": "GOOG", "tag": "dual_class", "tf": [DAILY]},
    {"sym": "JNJ", "tag": "low_volatility", "tf": [DAILY]},
    {"sym": "PLTR", "tag": "mid_cap", "tf": [DAILY]},
    {"sym": "SOFI", "tag": "lower_price", "tf": [DAILY]},
    {"sym": "SMCI", "tag": "extreme_vol_halts", "tf": [DAILY, HOURLY]},
    {"sym": "SOUN", "tag": "low_liquidity_smallcap", "tf": [DAILY, HOURLY, FIVEMIN]},
]

# --- Naming helpers -----------------------------------------------------------


def safe_filename(symbol: str) -> str:
    return symbol.replace(" ", "_").replace("/", "_").replace(".", "_").upper()


def parquet_name(symbol: str, tf_label: str, what_to_show: str) -> str:
    """Canonical parquet filename shared by all fetchers."""
    safe_sym = safe_filename(symbol)
    wts = what_to_show.lower()
    return f"{safe_sym}_{tf_label}_{wts}.parquet"


# --- Logging helper -----------------------------------------------------------


def setup_logging(name: str) -> logging.Logger:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-7s  %(message)s",
        datefmt="%H:%M:%S",
    )
    return logging.getLogger(name)
