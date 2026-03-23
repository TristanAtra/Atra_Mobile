"""
Twelve Data Reference Data Fetcher - Phase 5 of Data Sanity Check
==================================================================
Fetches the same 15-stock test matrix from Twelve Data API
for comparison against IBKR, EODHD, and FMP.

Usage:
    python -m scripts.data_sanity_check.twelvedata_fetcher   (from Backend/)

Prerequisites:
    - TWELVE_DATA_API_KEY set in Backend/.env.local
"""

import os
import sys
import time
from datetime import datetime

import pandas as pd
import requests

from scripts.data_sanity_check.shared import (
    REF_DATA_DIR,
    STOCK_TEST_MATRIX,
    date_range_for_duration,
    load_env,
    parquet_name,
    setup_logging,
)

load_env()

log = setup_logging("twelvedata_fetcher")

TD_BASE_URL = "https://api.twelvedata.com"
TD_API_KEY = os.getenv("TWELVE_DATA_API_KEY", "")
OUTPUT_DIR = REF_DATA_DIR / "twelvedata"

# Free tier: 8 req/min, 800 req/day.  8 seconds between requests is safe.
PACING_DELAY_SEC = 8

# ---------------------------------------------------------------------------
#  Symbol normalization
# ---------------------------------------------------------------------------


def _normalize_symbol_td(symbol: str) -> str:
    """
    Convert user symbol to Twelve Data format.
    Twelve Data uses plain tickers for US stocks.
    Share classes: BRK.B (dot-separated).
    """
    s = symbol.strip().upper()
    if ":" in s:
        s = s.split(":")[1]
    # "BRK B" -> "BRK.B"
    if " " in s:
        parts = s.split()
        if len(parts) == 2 and len(parts[1]) == 1:
            return f"{parts[0]}.{parts[1]}"
    # Remove exchange suffixes like AAPL.US
    if "." in s:
        base, rest = s.split(".", 1)
        if rest in ("US", "NYSE", "NASDAQ"):
            return base
    return s


# ---------------------------------------------------------------------------
#  Interval mapping
# ---------------------------------------------------------------------------


def _td_interval(tf_label: str) -> str:
    """Map canonical tf_label to Twelve Data interval string."""
    mapping = {
        "1day": "1day",
        "1hour": "1h",
        "5min": "5min",
        "1min": "1min",
    }
    return mapping.get(tf_label, "1day")


# ---------------------------------------------------------------------------
#  Fetch
# ---------------------------------------------------------------------------


def _fetch_td(
    symbol_td: str,
    tf_label: str,
    from_dt: datetime,
    to_dt: datetime,
) -> pd.DataFrame | None:
    """Fetch OHLCV data from Twelve Data time_series endpoint."""
    interval = _td_interval(tf_label)
    url = f"{TD_BASE_URL}/time_series"
    params = {
        "symbol": symbol_td,
        "interval": interval,
        "start_date": from_dt.strftime("%Y-%m-%d %H:%M:%S"),
        "end_date": to_dt.strftime("%Y-%m-%d %H:%M:%S"),
        "outputsize": 5000,
        "format": "JSON",
        "apikey": TD_API_KEY,
    }

    resp = requests.get(url, params=params, timeout=30)

    if resp.status_code == 429:
        log.warning("  Rate-limited, waiting 60s ...")
        time.sleep(60)
        resp = requests.get(url, params=params, timeout=30)

    if resp.status_code != 200:
        log.error("  HTTP %d from TwelveData for %s %s: %s", resp.status_code, symbol_td, tf_label, resp.text[:300])
        return None

    body = resp.json()

    if body.get("status") == "error":
        log.error("  API error for %s %s: %s", symbol_td, tf_label, body.get("message", ""))
        return None

    values = body.get("values")
    if not values:
        return None

    df = pd.DataFrame(values)

    # Parse datetime column
    df["datetime"] = pd.to_datetime(df["datetime"], utc=True)
    df.set_index("datetime", inplace=True)

    ohlcv = pd.DataFrame(index=df.index)
    for col in ("open", "high", "low", "close"):
        ohlcv[col] = pd.to_numeric(df[col], errors="coerce") if col in df.columns else float("nan")
    ohlcv["volume"] = pd.to_numeric(df.get("volume", 0), errors="coerce").fillna(0)
    ohlcv = ohlcv.astype(float)

    # Twelve Data returns newest-first; sort ascending
    ohlcv.sort_index(inplace=True)
    return ohlcv


# ---------------------------------------------------------------------------
#  Main
# ---------------------------------------------------------------------------


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if not TD_API_KEY:
        log.error("TWELVE_DATA_API_KEY not set. Add it to Backend/.env.local")
        return 1

    total = sum(len(e["tf"]) for e in STOCK_TEST_MATRIX)
    log.info("=" * 65)
    log.info("Twelve Data Reference Data Fetcher - Stock Phase")
    log.info("Stocks: %d   Requests: %d", len(STOCK_TEST_MATRIX), total)
    log.info("Output: %s", OUTPUT_DIR)
    log.info("Pacing: %ds between requests (free tier: 8 req/min)", PACING_DELAY_SEC)
    log.info("=" * 65)

    succeeded = 0
    failed = 0
    req_num = 0

    for entry in STOCK_TEST_MATRIX:
        symbol = entry["sym"]
        tag = entry["tag"]
        symbol_td = _normalize_symbol_td(symbol)

        for tf_label, duration, what_to_show in entry["tf"]:
            req_num += 1
            from_dt, to_dt = date_range_for_duration(duration)

            log.info(
                "-- [%d/%d] %s -> %s  tf=%s  show=%s (%s) --",
                req_num,
                total,
                symbol,
                symbol_td,
                tf_label,
                what_to_show,
                tag,
            )

            try:
                df = _fetch_td(symbol_td, tf_label, from_dt, to_dt)

                if df is None or df.empty:
                    log.warning("  No data returned")
                    failed += 1
                else:
                    fname = parquet_name(symbol, tf_label, what_to_show)
                    df.to_parquet(OUTPUT_DIR / fname, engine="pyarrow")
                    log.info(
                        "  Saved %d bars  [%s -> %s]  -> %s",
                        len(df),
                        df.index.min().strftime("%Y-%m-%d %H:%M"),
                        df.index.max().strftime("%Y-%m-%d %H:%M"),
                        fname,
                    )
                    succeeded += 1
            except Exception as exc:
                log.error("  FAILED: %s", exc)
                failed += 1

            if req_num < total:
                time.sleep(PACING_DELAY_SEC)

    log.info("=" * 65)
    log.info("DONE  -  %d succeeded,  %d failed,  %d total", succeeded, failed, total)
    log.info("Files saved to: %s", OUTPUT_DIR)
    log.info("=" * 65)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
