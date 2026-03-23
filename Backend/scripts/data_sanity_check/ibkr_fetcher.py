"""
IBKR Reference Data Fetcher - Phase 1 of Data Sanity Check
===========================================================
Connects to a running TWS / IB Gateway instance and fetches OHLCV data
for a curated set of 15 US stocks across multiple timeframes.

Saves each result as a Parquet file under reference_data/ibkr/.

Usage:
    python -m scripts.data_sanity_check.ibkr_fetcher          (from Backend/)
    python scripts/data_sanity_check/ibkr_fetcher.py           (direct run)

Prerequisites:
    - TWS or IB Gateway running with API enabled on the configured port
    - US equity market data subscription active on the account
    - ib_insync installed  (pip install ib_insync)
"""

import logging
import os
import sys
import time
from pathlib import Path

import pandas as pd
from ib_insync import IB, Stock, util

# --- Configuration -----------------------------------------------------------

TWS_HOST = "127.0.0.1"
TWS_PORT = int(os.getenv("TWS_PORT", "7497"))  # 7497=paper, 7496=live
TWS_CLIENT_ID = 10  # Avoid collision with other connections

PACING_DELAY_SEC = 12  # Stay under 60 requests / 10 min

OUTPUT_DIR = Path(__file__).resolve().parent / "reference_data" / "ibkr"

# --- Test Matrix -------------------------------------------------------------
# Each entry: (symbol, exchange, currency, tag explaining WHY it's here,
#              list of (barSize, duration, whatToShow) tuples to fetch)

_DAILY = ("1 day", "120 D", "ADJUSTED_LAST")
_DAILY_R = ("1 day", "120 D", "TRADES")  # raw (unadjusted)
_HOURLY = ("1 hour", "30 D", "ADJUSTED_LAST")
_5MIN = ("5 mins", "10 D", "ADJUSTED_LAST")
_1MIN = ("1 min", "5 D", "ADJUSTED_LAST")

# Stocks that need BOTH adjusted + raw daily (for split/dividend checks)
_NEEDS_RAW = {"NVDA", "AMZN", "GE", "T"}

STOCK_TEST_MATRIX = [
    # Baseline / high-liquidity
    {"sym": "AAPL", "tag": "baseline_liquid", "tf": [_DAILY, _HOURLY, _5MIN, _1MIN]},
    {"sym": "MSFT", "tag": "baseline_liquid_2", "tf": [_DAILY]},
    # Volatility
    {"sym": "TSLA", "tag": "high_volatility", "tf": [_DAILY, _HOURLY, _5MIN]},
    # Symbol normalization (share class)
    {"sym": "BRK B", "tag": "share_class_dot", "tf": [_DAILY, _HOURLY]},
    # Recent split (NVDA 10:1 Jun 2024)
    {"sym": "NVDA", "tag": "recent_split", "tf": [_DAILY, _DAILY_R]},
    # Older split (AMZN 20:1 Jun 2022)
    {"sym": "AMZN", "tag": "older_split", "tf": [_DAILY, _DAILY_R]},
    # Reverse split (GE 1:8 Aug 2021)
    {"sym": "GE", "tag": "reverse_split", "tf": [_DAILY, _DAILY_R]},
    # High dividend
    {"sym": "T", "tag": "high_dividend", "tf": [_DAILY, _DAILY_R]},
    # ETF reference
    {"sym": "SPY", "tag": "etf_reference", "tf": [_DAILY, _HOURLY]},
    # Dual-class
    {"sym": "GOOG", "tag": "dual_class", "tf": [_DAILY]},
    # Low volatility
    {"sym": "JNJ", "tag": "low_volatility", "tf": [_DAILY]},
    # Mid-cap
    {"sym": "PLTR", "tag": "mid_cap", "tf": [_DAILY]},
    # Lower-price stock
    {"sym": "SOFI", "tag": "lower_price", "tf": [_DAILY]},
    # Extreme volatility / halt history
    {"sym": "SMCI", "tag": "extreme_vol_halts", "tf": [_DAILY, _HOURLY]},
    # Micro-cap / low liquidity
    {"sym": "SOUN", "tag": "low_liquidity_smallcap", "tf": [_DAILY, _HOURLY, _5MIN]},
]

# --- Logging -----------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("ibkr_fetcher")

# --- Helpers -----------------------------------------------------------------


def _safe_filename(symbol: str) -> str:
    return symbol.replace(" ", "_").replace("/", "_").replace(".", "_").upper()


def _bars_to_dataframe(bars) -> pd.DataFrame | None:
    if not bars:
        return None
    df = util.df(bars)
    if df is None or df.empty:
        return None
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], utc=True)
        df.set_index("date", inplace=True)
    rename_map = {}
    for col in ("barCount", "average"):
        if col in df.columns:
            rename_map[col] = col
    df = df[["open", "high", "low", "close", "volume"]].copy()
    df = df.astype(float)
    return df


def _build_contract(symbol: str) -> Stock:
    return Stock(symbol, "SMART", "USD")


def fetch_and_save(
    ib: IB,
    symbol: str,
    tag: str,
    bar_size: str,
    duration: str,
    what_to_show: str,
) -> bool:
    """Fetch one (symbol, timeframe) from IBKR and save as Parquet. Returns True on success."""
    contract = _build_contract(symbol)
    safe_sym = _safe_filename(symbol)
    # Normalize IBKR bar_size to canonical tf_label matching shared.py
    _ibkr_tf_map = {"1 day": "1day", "1 hour": "1hour", "5 mins": "5min", "1 min": "1min"}
    tf_label = _ibkr_tf_map.get(bar_size, bar_size.replace(" ", ""))
    wts_label = what_to_show.lower()
    filename = f"{safe_sym}_{tf_label}_{wts_label}.parquet"
    out_path = OUTPUT_DIR / filename

    log.info("Requesting  %-6s  bar=%s  dur=%s  show=%s", symbol, bar_size, duration, what_to_show)
    try:
        bars = ib.reqHistoricalData(
            contract,
            endDateTime="",
            durationStr=duration,
            barSizeSetting=bar_size,
            whatToShow=what_to_show,
            useRTH=True,
            formatDate=2,  # UTC timestamps
        )
    except Exception as exc:
        log.error("  IBKR request FAILED for %s %s: %s", symbol, bar_size, exc)
        return False

    df = _bars_to_dataframe(bars)
    if df is None or df.empty:
        log.warning("  No data returned for %s %s", symbol, bar_size)
        return False

    df.to_parquet(out_path, engine="pyarrow")
    log.info(
        "  Saved %d bars  [%s -> %s]  -> %s",
        len(df),
        df.index.min().strftime("%Y-%m-%d %H:%M"),
        df.index.max().strftime("%Y-%m-%d %H:%M"),
        filename,
    )
    return True


# --- Main --------------------------------------------------------------------


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Count total requests for progress display
    total_requests = sum(len(entry["tf"]) for entry in STOCK_TEST_MATRIX)
    log.info("=" * 65)
    log.info("IBKR Reference Data Fetcher - Stock Phase")
    log.info("TWS: %s:%s  clientId=%s", TWS_HOST, TWS_PORT, TWS_CLIENT_ID)
    log.info(
        "Stocks: %d   Requests: %d   Est. time: ~%d min",
        len(STOCK_TEST_MATRIX),
        total_requests,
        max(1, (total_requests * PACING_DELAY_SEC) // 60),
    )
    log.info("Output: %s", OUTPUT_DIR)
    log.info("=" * 65)

    ib = IB()
    try:
        ib.connect(TWS_HOST, TWS_PORT, clientId=TWS_CLIENT_ID, timeout=20)
    except Exception as exc:
        log.error("Could not connect to TWS at %s:%s - is TWS running with API enabled?", TWS_HOST, TWS_PORT)
        log.error("Error: %s", exc)
        sys.exit(1)

    log.info("Connected to IBKR  (server version %s)", ib.client.serverVersion())

    succeeded = 0
    failed = 0
    request_num = 0

    for entry in STOCK_TEST_MATRIX:
        symbol = entry["sym"]
        tag = entry["tag"]
        timeframes = entry["tf"]

        for bar_size, duration, what_to_show in timeframes:
            request_num += 1
            log.info("-- [%d/%d] %s (%s) --", request_num, total_requests, symbol, tag)

            ok = fetch_and_save(ib, symbol, tag, bar_size, duration, what_to_show)
            if ok:
                succeeded += 1
            else:
                failed += 1

            if request_num < total_requests:
                log.info("  Pacing delay %ds ...", PACING_DELAY_SEC)
                time.sleep(PACING_DELAY_SEC)

    ib.disconnect()

    log.info("=" * 65)
    log.info("DONE  -  %d succeeded,  %d failed,  %d total", succeeded, failed, total_requests)
    log.info("Files saved to: %s", OUTPUT_DIR)
    log.info("=" * 65)

    if failed > 0:
        log.warning("Some requests failed. Check logs above for details.")
        log.warning("Common causes: missing market data subscription, symbol not found, TWS pacing limit.")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
