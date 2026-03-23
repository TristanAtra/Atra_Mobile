"""
EODHD Reference Data Fetcher - Phase 2 of Data Sanity Check
============================================================
Fetches the same 15-stock test matrix from EODHD API for comparison against IBKR.

Usage:
    python scripts/data_sanity_check/eodhd_fetcher.py     (from Backend/)

Prerequisites:
    - EODHD_API_KEY set in Backend/.env.local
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

log = setup_logging("eodhd_fetcher")

EODHD_BASE_URL = "https://eodhistoricaldata.com/api"
EODHD_API_KEY = os.getenv("EODHD_API_KEY", "")
OUTPUT_DIR = REF_DATA_DIR / "eodhd"

# Pacing: EODHD allows ~10 req/s on most plans, but be safe.
PACING_DELAY_SEC = 2

# --- Symbol normalization (matches data_provider.py logic) --------------------

FOREX_CURRENCIES = {"USD", "EUR", "GBP", "JPY", "AUD", "CAD", "CHF", "NZD"}


def _normalize_symbol(symbol: str) -> str:
    """Convert user symbol to EODHD format. Mirrors DataProvider.normalize_symbol."""
    s = symbol.strip().upper()
    if ":" in s:
        s = s.split(":")[1]
    if "." in s:
        base, rest = s.split(".", 1)
        if len(rest) == 1 and rest.isalpha():
            return f"{base}-{rest}.US"
        return s
    # "BRK B" -> "BRK-B.US"
    if " " in s:
        parts = s.split()
        if len(parts) == 2 and len(parts[1]) == 1:
            return f"{parts[0]}-{parts[1]}.US"
    if len(s) == 6 and s.isalpha():
        base, quote = s[:3], s[3:]
        if base in FOREX_CURRENCIES or quote in FOREX_CURRENCIES:
            return f"{s}.FOREX"
    if 1 <= len(s) <= 5 and s.isalnum():
        return f"{s}.US"
    return s


# --- EODHD interval mapping ---------------------------------------------------


def _eodhd_interval(tf_label: str) -> tuple[str, str]:
    """
    Map canonical tf_label to (EODHD endpoint_type, interval_param).
    endpoint_type: 'eod' or 'intraday'
    """
    mapping = {
        "1day": ("eod", ""),
        "1hour": ("intraday", "1h"),
        "5min": ("intraday", "5m"),
        "1min": ("intraday", "1m"),
    }
    return mapping.get(tf_label, ("eod", ""))


# --- Fetch functions ----------------------------------------------------------


def _fetch_eod(symbol_eodhd: str, from_dt: datetime, to_dt: datetime) -> pd.DataFrame | None:
    """Fetch daily data from EODHD /eod endpoint. Returns df with both raw and adjusted."""
    url = f"{EODHD_BASE_URL}/eod/{symbol_eodhd}"
    params = {
        "api_token": EODHD_API_KEY,
        "from": from_dt.strftime("%Y-%m-%d"),
        "to": to_dt.strftime("%Y-%m-%d"),
        "fmt": "json",
    }
    resp = requests.get(url, params=params, timeout=30)
    if resp.status_code == 429:
        log.warning("  Rate-limited, waiting 20s ...")
        time.sleep(20)
        resp = requests.get(url, params=params, timeout=30)
    if resp.status_code != 200:
        log.error("  HTTP %d from EODHD for %s: %s", resp.status_code, symbol_eodhd, resp.text[:200])
        return None
    data = resp.json()
    if isinstance(data, dict) and "data" in data:
        data = data["data"]
    if not data:
        return None
    df = pd.DataFrame(data)
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], utc=True)
        df.set_index("date", inplace=True)
    elif "datetime" in df.columns:
        df["datetime"] = pd.to_datetime(df["datetime"], utc=True)
        df.set_index("datetime", inplace=True)
    return df


def _fetch_intraday(symbol_eodhd: str, interval: str, from_dt: datetime, to_dt: datetime) -> pd.DataFrame | None:
    """Fetch intraday data from EODHD /intraday endpoint."""
    url = f"{EODHD_BASE_URL}/intraday/{symbol_eodhd}"
    params = {
        "api_token": EODHD_API_KEY,
        "interval": interval,
        "from": int(from_dt.timestamp()),
        "to": int(to_dt.timestamp()),
        "fmt": "json",
    }
    resp = requests.get(url, params=params, timeout=30)
    if resp.status_code == 429:
        log.warning("  Rate-limited, waiting 20s ...")
        time.sleep(20)
        resp = requests.get(url, params=params, timeout=30)
    if resp.status_code != 200:
        log.error("  HTTP %d from EODHD for %s %s: %s", resp.status_code, symbol_eodhd, interval, resp.text[:200])
        return None
    data = resp.json()
    if isinstance(data, dict) and "data" in data:
        data = data["data"]
    if not data:
        return None
    df = pd.DataFrame(data)
    # Intraday returns 'timestamp' (unix) or 'datetime'
    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="s", utc=True)
        df.set_index("timestamp", inplace=True)
    elif "datetime" in df.columns:
        df["datetime"] = pd.to_datetime(df["datetime"], utc=True)
        df.set_index("datetime", inplace=True)
    return df


def _extract_ohlcv(df: pd.DataFrame, adjusted: bool = True) -> pd.DataFrame | None:
    """
    Extract and normalize an OHLCV DataFrame from raw EODHD response.
    For daily adjusted data, uses adjusted_close and scales OHL by the adj ratio.
    """
    if df is None or df.empty:
        return None
    out = pd.DataFrame(index=df.index)
    if adjusted and "adjusted_close" in df.columns and "close" in df.columns:
        close_raw = pd.to_numeric(df["close"], errors="coerce")
        adj_close = pd.to_numeric(df["adjusted_close"], errors="coerce")
        ratio = (adj_close / close_raw).replace([float("inf"), -float("inf")], 1.0).fillna(1.0)
        out["open"] = pd.to_numeric(df["open"], errors="coerce") * ratio
        out["high"] = pd.to_numeric(df["high"], errors="coerce") * ratio
        out["low"] = pd.to_numeric(df["low"], errors="coerce") * ratio
        out["close"] = adj_close
        out["volume"] = pd.to_numeric(df.get("volume", 0), errors="coerce").fillna(0)
    else:
        for col in ("open", "high", "low", "close"):
            out[col] = pd.to_numeric(df[col], errors="coerce") if col in df.columns else float("nan")
        out["volume"] = pd.to_numeric(df.get("volume", 0), errors="coerce").fillna(0)
    out = out.astype(float)
    return out


# --- Main loop ----------------------------------------------------------------


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if not EODHD_API_KEY:
        log.error("EODHD_API_KEY not set. Add it to Backend/.env.local")
        return 1

    total = sum(len(e["tf"]) for e in STOCK_TEST_MATRIX)
    log.info("=" * 65)
    log.info("EODHD Reference Data Fetcher - Stock Phase")
    log.info("Stocks: %d   Requests: %d", len(STOCK_TEST_MATRIX), total)
    log.info("Output: %s", OUTPUT_DIR)
    log.info("=" * 65)

    succeeded = 0
    failed = 0
    req_num = 0

    for entry in STOCK_TEST_MATRIX:
        symbol = entry["sym"]
        tag = entry["tag"]
        symbol_eodhd = _normalize_symbol(symbol)

        for tf_label, duration, what_to_show in entry["tf"]:
            req_num += 1
            from_dt, to_dt = date_range_for_duration(duration)
            log.info(
                "-- [%d/%d] %s -> %s  tf=%s  show=%s (%s) --",
                req_num,
                total,
                symbol,
                symbol_eodhd,
                tf_label,
                what_to_show,
                tag,
            )

            endpoint_type, interval = _eodhd_interval(tf_label)

            try:
                if endpoint_type == "eod":
                    raw_df = _fetch_eod(symbol_eodhd, from_dt, to_dt)
                    is_adjusted = what_to_show == "ADJUSTED_LAST"
                    df = _extract_ohlcv(raw_df, adjusted=is_adjusted)
                else:
                    raw_df = _fetch_intraday(symbol_eodhd, interval, from_dt, to_dt)
                    df = _extract_ohlcv(raw_df, adjusted=False)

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
