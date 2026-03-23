"""
Polygon.io Reference Data Fetcher - Phase 6 of Data Sanity Check
=================================================================
Fetches the same 15-stock test matrix from Polygon.io Aggregates API
for comparison against IBKR, EODHD, FMP, and Twelve Data.

Usage:
    python -m scripts.data_sanity_check.polygon_fetcher   (from Backend/)

Prerequisites:
    - POLYGON_API_KEY set in Backend/.env.local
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

log = setup_logging("polygon_fetcher")

POLYGON_BASE_URL = "https://api.polygon.io"
POLYGON_API_KEY = os.getenv("POLYGON_API_KEY", "")
OUTPUT_DIR = REF_DATA_DIR / "polygon"

# Free tier: 5 req/min. 13s between requests is safe.
PACING_DELAY_SEC = 13

# ---------------------------------------------------------------------------
#  Symbol normalization
# ---------------------------------------------------------------------------


def _normalize_symbol_polygon(symbol: str) -> str:
    """
    Convert user symbol to Polygon format.
    Polygon uses plain tickers; share classes are not hyphenated.
    "BRK B" -> "BRK.B"  (Polygon actually doesn't use BRK.B, just checking)
    Actually Polygon uses "BRK.B" with a dot for share classes.
    """
    s = symbol.strip().upper()
    if ":" in s:
        s = s.split(":")[1]
    # "BRK B" -> "BRK.B"
    if " " in s:
        parts = s.split()
        if len(parts) == 2 and len(parts[1]) == 1:
            return f"{parts[0]}.{parts[1]}"
    # Remove exchange suffixes
    if "." in s:
        base, rest = s.split(".", 1)
        if rest in ("US", "NYSE", "NASDAQ"):
            return base
    return s


# ---------------------------------------------------------------------------
#  Interval mapping
# ---------------------------------------------------------------------------


def _polygon_timespan(tf_label: str) -> tuple[int, str]:
    """
    Map canonical tf_label to (multiplier, timespan) for Polygon aggs endpoint.
    Returns e.g. (1, "day"), (1, "hour"), (5, "minute"), (1, "minute").
    """
    mapping = {
        "1day": (1, "day"),
        "1hour": (1, "hour"),
        "5min": (5, "minute"),
        "1min": (1, "minute"),
    }
    return mapping.get(tf_label, (1, "day"))


# ---------------------------------------------------------------------------
#  Fetch
# ---------------------------------------------------------------------------


def _fetch_polygon(
    symbol_pg: str,
    tf_label: str,
    from_dt: datetime,
    to_dt: datetime,
    adjusted: bool = True,
) -> pd.DataFrame | None:
    """
    Fetch OHLCV data from Polygon /v2/aggs/ticker endpoint.
    """
    multiplier, timespan = _polygon_timespan(tf_label)

    from_str = from_dt.strftime("%Y-%m-%d")
    to_str = to_dt.strftime("%Y-%m-%d")

    url = f"{POLYGON_BASE_URL}/v2/aggs/ticker/{symbol_pg}/range/{multiplier}/{timespan}/{from_str}/{to_str}"
    params = {
        "adjusted": "true" if adjusted else "false",
        "sort": "asc",
        "limit": 50000,
        "apiKey": POLYGON_API_KEY,
    }

    resp = requests.get(url, params=params, timeout=30)

    if resp.status_code == 429:
        log.warning("  Rate-limited, waiting 60s ...")
        time.sleep(60)
        resp = requests.get(url, params=params, timeout=30)

    if resp.status_code == 403:
        log.error("  HTTP 403 Forbidden for %s %s - check Polygon plan", symbol_pg, tf_label)
        return None

    if resp.status_code != 200:
        log.error("  HTTP %d from Polygon for %s %s: %s", resp.status_code, symbol_pg, tf_label, resp.text[:300])
        return None

    body = resp.json()

    if body.get("status") == "ERROR" or body.get("status") == "NOT_FOUND":
        log.error("  API error for %s %s: %s", symbol_pg, tf_label, body.get("error", body.get("message", "")))
        return None

    results = body.get("results")
    if not results:
        log.warning(
            "  No results in response for %s %s (resultsCount=%s)", symbol_pg, tf_label, body.get("resultsCount", 0)
        )
        return None

    df = pd.DataFrame(results)

    # Polygon returns timestamp 't' in milliseconds
    df["datetime"] = pd.to_datetime(df["t"], unit="ms", utc=True)
    df.set_index("datetime", inplace=True)

    # Polygon column names: o, h, l, c, v, vw, n, t
    ohlcv = pd.DataFrame(index=df.index)
    ohlcv["open"] = pd.to_numeric(df["o"], errors="coerce")
    ohlcv["high"] = pd.to_numeric(df["h"], errors="coerce")
    ohlcv["low"] = pd.to_numeric(df["l"], errors="coerce")
    ohlcv["close"] = pd.to_numeric(df["c"], errors="coerce")
    ohlcv["volume"] = pd.to_numeric(df["v"], errors="coerce").fillna(0)
    ohlcv = ohlcv.astype(float)

    ohlcv.sort_index(inplace=True)
    return ohlcv


# ---------------------------------------------------------------------------
#  Main
# ---------------------------------------------------------------------------


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if not POLYGON_API_KEY:
        log.error("POLYGON_API_KEY not set. Add it to Backend/.env.local")
        return 1

    total = sum(len(e["tf"]) for e in STOCK_TEST_MATRIX)
    log.info("=" * 65)
    log.info("Polygon.io Reference Data Fetcher - Stock Phase")
    log.info("Stocks: %d   Requests: %d", len(STOCK_TEST_MATRIX), total)
    log.info("Output: %s", OUTPUT_DIR)
    log.info("Pacing: %ds between requests (free tier: 5 req/min)", PACING_DELAY_SEC)
    log.info("Estimated time: ~%d minutes", (total * PACING_DELAY_SEC) // 60 + 1)
    log.info("=" * 65)

    succeeded = 0
    failed = 0
    req_num = 0

    for entry in STOCK_TEST_MATRIX:
        symbol = entry["sym"]
        tag = entry["tag"]
        symbol_pg = _normalize_symbol_polygon(symbol)

        for tf_label, duration, what_to_show in entry["tf"]:
            req_num += 1
            from_dt, to_dt = date_range_for_duration(duration)
            is_adjusted = what_to_show == "ADJUSTED_LAST"

            log.info(
                "-- [%d/%d] %s -> %s  tf=%s  adj=%s (%s) --",
                req_num,
                total,
                symbol,
                symbol_pg,
                tf_label,
                is_adjusted,
                tag,
            )

            try:
                df = _fetch_polygon(symbol_pg, tf_label, from_dt, to_dt, adjusted=is_adjusted)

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
