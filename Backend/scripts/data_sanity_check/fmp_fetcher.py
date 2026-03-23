"""
FMP Reference Data Fetcher - Phase 3 of Data Sanity Check
==========================================================
Fetches the same 15-stock test matrix from Financial Modeling Prep API
for comparison against IBKR and EODHD.

Usage:
    python scripts/data_sanity_check/fmp_fetcher.py       (from Backend/)

Prerequisites:
    - FMP_API_KEY set in Backend/.env.local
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

log = setup_logging("fmp_fetcher")

FMP_BASE_URL = "https://financialmodelingprep.com/stable"
FMP_API_KEY = os.getenv("FMP_API_KEY", "")
OUTPUT_DIR = REF_DATA_DIR / "fmp"

PACING_DELAY_SEC = 1  # FMP free tier: 250 req/day; paid tiers are generous

# --- Symbol normalization for FMP ---------------------------------------------


def _normalize_symbol_fmp(symbol: str) -> str:
    """
    Convert user symbol to FMP format.
    FMP uses plain tickers for US stocks (AAPL, MSFT).
    Share classes: BRK-B (hyphenated).
    """
    s = symbol.strip().upper()
    if ":" in s:
        s = s.split(":")[1]
    # "BRK B" -> "BRK-B"
    if " " in s:
        parts = s.split()
        if len(parts) == 2 and len(parts[1]) == 1:
            return f"{parts[0]}-{parts[1]}"
    # Remove any exchange suffix if present (e.g. AAPL.US -> AAPL)
    if "." in s:
        base, rest = s.split(".", 1)
        if rest in ("US", "NYSE", "NASDAQ"):
            return base
        if len(rest) == 1 and rest.isalpha():
            return f"{base}-{rest}"
    return s


# --- FMP endpoint mapping -----------------------------------------------------


def _fmp_endpoint(tf_label: str, adjusted: bool) -> tuple[str, dict]:
    """
    Map canonical tf_label to (FMP endpoint path, extra params).
    Returns (endpoint_path, extra_params).
    """
    if tf_label == "1day":
        if adjusted:
            return "historical-price-eod/full", {}
        else:
            return "historical-price-eod/full", {"nonadjusted": "true"}
    intraday_map = {
        "1hour": "historical-chart/1hour",
        "5min": "historical-chart/5min",
        "1min": "historical-chart/1min",
    }
    endpoint = intraday_map.get(tf_label, "historical-chart/1hour")
    extra = {}
    if not adjusted:
        extra["nonadjusted"] = "true"
    return endpoint, extra


# --- Fetch function -----------------------------------------------------------


def _fetch_fmp(
    symbol_fmp: str,
    tf_label: str,
    from_dt: datetime,
    to_dt: datetime,
    adjusted: bool = True,
) -> pd.DataFrame | None:
    """Fetch OHLCV data from FMP API."""
    endpoint, extra_params = _fmp_endpoint(tf_label, adjusted)
    url = f"{FMP_BASE_URL}/{endpoint}"
    params = {
        "symbol": symbol_fmp,
        "from": from_dt.strftime("%Y-%m-%d"),
        "to": to_dt.strftime("%Y-%m-%d"),
        "apikey": FMP_API_KEY,
        **extra_params,
    }
    resp = requests.get(url, params=params, timeout=30)

    if resp.status_code == 429:
        log.warning("  Rate-limited, waiting 30s ...")
        time.sleep(30)
        resp = requests.get(url, params=params, timeout=30)

    if resp.status_code == 403:
        log.error("  HTTP 403 Forbidden for %s %s - check FMP plan/subscription", symbol_fmp, tf_label)
        return None

    if resp.status_code != 200:
        log.error("  HTTP %d from FMP for %s %s: %s", resp.status_code, symbol_fmp, tf_label, resp.text[:300])
        return None

    data = resp.json()

    # FMP daily /full endpoint wraps data in {"symbol": ..., "historical": [...]}
    if isinstance(data, dict):
        if "historical" in data:
            data = data["historical"]
        elif "data" in data:
            data = data["data"]

    if not data or not isinstance(data, list):
        return None

    df = pd.DataFrame(data)

    # Parse timestamps
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], utc=True)
        df.set_index("date", inplace=True)
    elif "datetime" in df.columns:
        df["datetime"] = pd.to_datetime(df["datetime"], utc=True)
        df.set_index("datetime", inplace=True)

    # Extract OHLCV columns
    ohlcv = pd.DataFrame(index=df.index)
    for col in ("open", "high", "low", "close"):
        ohlcv[col] = pd.to_numeric(df[col], errors="coerce") if col in df.columns else float("nan")
    ohlcv["volume"] = pd.to_numeric(df.get("volume", 0), errors="coerce").fillna(0)
    ohlcv = ohlcv.astype(float)

    # FMP daily returns newest-first; sort ascending
    ohlcv.sort_index(inplace=True)
    return ohlcv


# --- Main loop ----------------------------------------------------------------


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if not FMP_API_KEY:
        log.error("FMP_API_KEY not set. Add it to Backend/.env.local")
        return 1

    total = sum(len(e["tf"]) for e in STOCK_TEST_MATRIX)
    log.info("=" * 65)
    log.info("FMP Reference Data Fetcher - Stock Phase")
    log.info("Stocks: %d   Requests: %d", len(STOCK_TEST_MATRIX), total)
    log.info("Output: %s", OUTPUT_DIR)
    log.info("=" * 65)

    succeeded = 0
    failed = 0
    req_num = 0

    for entry in STOCK_TEST_MATRIX:
        symbol = entry["sym"]
        tag = entry["tag"]
        symbol_fmp = _normalize_symbol_fmp(symbol)

        for tf_label, duration, what_to_show in entry["tf"]:
            req_num += 1
            from_dt, to_dt = date_range_for_duration(duration)
            is_adjusted = what_to_show == "ADJUSTED_LAST"

            log.info(
                "-- [%d/%d] %s -> %s  tf=%s  adj=%s (%s) --",
                req_num,
                total,
                symbol,
                symbol_fmp,
                tf_label,
                is_adjusted,
                tag,
            )

            try:
                df = _fetch_fmp(symbol_fmp, tf_label, from_dt, to_dt, adjusted=is_adjusted)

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
