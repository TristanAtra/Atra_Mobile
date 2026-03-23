"""
Alpha Vantage Reference Data Fetcher - Phase 7 of Data Sanity Check
====================================================================
Fetches daily stock data from Alpha Vantage free tier for comparison.

Free tier restrictions (as of 2026):
  - TIME_SERIES_DAILY with outputsize=compact only (100 bars)
  - TIME_SERIES_DAILY_ADJUSTED is PREMIUM ONLY
  - TIME_SERIES_INTRADAY is PREMIUM ONLY
  - 25 requests/day, 5 requests/minute

This fetcher saves unadjusted daily data.  For stocks without recent
splits/dividends the prices equal adjusted values.  For stocks with
dividends (T) or splits (GE, NVDA), the comparison engine will show
the unadjusted-vs-adjusted gap, which is itself useful diagnostic info.

Usage:
    python -m scripts.data_sanity_check.alpha_vantage_fetcher   (from Backend/)
"""

import os
import sys
import time
from datetime import datetime

import pandas as pd
import requests

from scripts.data_sanity_check.shared import (
    REF_DATA_DIR,
    date_range_for_duration,
    load_env,
    parquet_name,
    setup_logging,
)

load_env()

log = setup_logging("alpha_vantage_fetcher")

AV_BASE_URL = "https://www.alphavantage.co/query"
AV_API_KEY = os.getenv("ALPHA_VANTAGE_API_KEY", "")
OUTPUT_DIR = REF_DATA_DIR / "alphavantage"

PACING_DELAY_SEC = 13

# ---------------------------------------------------------------------------
#  15 stocks, daily only = 15 requests (fits free-tier 25/day cap)
#  Each is saved once as adjusted_last (for IBKR comparison) and
#  once as trades (for raw comparison where IBKR has TRADES files).
#  That is 15 unique API calls producing 2 files each = 30 files.
# ---------------------------------------------------------------------------

AV_SYMBOLS = [
    {"sym": "AAPL", "tag": "baseline_liquid"},
    {"sym": "MSFT", "tag": "baseline_liquid_2"},
    {"sym": "TSLA", "tag": "high_volatility"},
    {"sym": "BRK B", "tag": "share_class_dot"},
    {"sym": "NVDA", "tag": "recent_split"},
    {"sym": "AMZN", "tag": "older_split"},
    {"sym": "GE", "tag": "reverse_split"},
    {"sym": "T", "tag": "high_dividend"},
    {"sym": "SPY", "tag": "etf_reference"},
    {"sym": "GOOG", "tag": "dual_class"},
    {"sym": "JNJ", "tag": "low_volatility"},
    {"sym": "PLTR", "tag": "mid_cap"},
    {"sym": "SOFI", "tag": "lower_price"},
    {"sym": "SMCI", "tag": "extreme_vol_halts"},
    {"sym": "SOUN", "tag": "low_liquidity_smallcap"},
]

# ---------------------------------------------------------------------------
#  Symbol normalization
# ---------------------------------------------------------------------------


def _normalize_symbol_av(symbol: str) -> str:
    """Alpha Vantage uses plain tickers; share classes use hyphen: BRK-B."""
    s = symbol.strip().upper()
    if ":" in s:
        s = s.split(":")[1]
    if " " in s:
        parts = s.split()
        if len(parts) == 2 and len(parts[1]) == 1:
            return f"{parts[0]}-{parts[1]}"
    if "." in s:
        base, rest = s.split(".", 1)
        if rest in ("US", "NYSE", "NASDAQ"):
            return base
    return s


# ---------------------------------------------------------------------------
#  Fetch
# ---------------------------------------------------------------------------


def _fetch_av_daily(
    symbol_av: str,
    from_dt: datetime,
    to_dt: datetime,
) -> pd.DataFrame | None:
    """Fetch unadjusted daily OHLCV from Alpha Vantage (free-tier compatible)."""
    params = {
        "function": "TIME_SERIES_DAILY",
        "symbol": symbol_av,
        "outputsize": "compact",
        "apikey": AV_API_KEY,
    }

    resp = requests.get(AV_BASE_URL, params=params, timeout=30)

    if resp.status_code == 429:
        log.warning("  Rate-limited, waiting 60s ...")
        time.sleep(60)
        resp = requests.get(AV_BASE_URL, params=params, timeout=30)

    if resp.status_code != 200:
        log.error("  HTTP %d from Alpha Vantage for %s: %s", resp.status_code, symbol_av, resp.text[:300])
        return None

    body = resp.json()

    if "Error Message" in body:
        log.error("  API error for %s: %s", symbol_av, body["Error Message"])
        return None

    if "Note" in body or "Information" in body:
        msg = body.get("Note", body.get("Information", ""))
        log.warning("  API limit note: %s", msg[:200])
        return None

    ts_data = body.get("Time Series (Daily)")
    if not ts_data:
        log.warning("  No time series data for %s", symbol_av)
        return None

    df = pd.DataFrame.from_dict(ts_data, orient="index")
    df.index = pd.to_datetime(df.index, utc=True)
    df.sort_index(inplace=True)

    df = df[(df.index >= pd.Timestamp(from_dt, tz="UTC")) & (df.index <= pd.Timestamp(to_dt, tz="UTC"))]

    if df.empty:
        return None

    ohlcv = pd.DataFrame(index=df.index)
    ohlcv["open"] = pd.to_numeric(df["1. open"], errors="coerce")
    ohlcv["high"] = pd.to_numeric(df["2. high"], errors="coerce")
    ohlcv["low"] = pd.to_numeric(df["3. low"], errors="coerce")
    ohlcv["close"] = pd.to_numeric(df["4. close"], errors="coerce")
    ohlcv["volume"] = pd.to_numeric(df["5. volume"], errors="coerce").fillna(0)
    ohlcv = ohlcv.astype(float)
    return ohlcv


# ---------------------------------------------------------------------------
#  Main
# ---------------------------------------------------------------------------


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if not AV_API_KEY:
        log.error("ALPHA_VANTAGE_API_KEY not set. Add it to Backend/.env.local")
        return 1

    total = len(AV_SYMBOLS)
    log.info("=" * 65)
    log.info("Alpha Vantage Reference Data Fetcher - Stock Phase (Free Tier)")
    log.info("Stocks: %d   API calls: %d  (daily unadjusted only)", total, total)
    log.info("Output: %s", OUTPUT_DIR)
    log.info("Pacing: %ds between requests (free tier: 5 req/min, 25 req/day)", PACING_DELAY_SEC)
    log.info("NOTE: Adjusted and intraday endpoints require premium plan.")
    log.info("=" * 65)

    succeeded = 0
    failed = 0

    from_dt, to_dt = date_range_for_duration("120 D")

    for i, entry in enumerate(AV_SYMBOLS, 1):
        symbol = entry["sym"]
        tag = entry["tag"]
        symbol_av = _normalize_symbol_av(symbol)

        log.info("-- [%d/%d] %s -> %s  tf=1day (unadjusted) (%s) --", i, total, symbol, symbol_av, tag)

        try:
            df = _fetch_av_daily(symbol_av, from_dt, to_dt)

            if df is None or df.empty:
                log.warning("  No data returned")
                failed += 1
            else:
                fname_adj = parquet_name(symbol, "1day", "ADJUSTED_LAST")
                fname_raw = parquet_name(symbol, "1day", "TRADES")
                df.to_parquet(OUTPUT_DIR / fname_adj, engine="pyarrow")
                df.to_parquet(OUTPUT_DIR / fname_raw, engine="pyarrow")
                log.info(
                    "  Saved %d bars  [%s -> %s]  -> %s + %s",
                    len(df),
                    df.index.min().strftime("%Y-%m-%d"),
                    df.index.max().strftime("%Y-%m-%d"),
                    fname_adj,
                    fname_raw,
                )
                succeeded += 1
        except Exception as exc:
            log.error("  FAILED: %s", exc)
            failed += 1

        if i < total:
            time.sleep(PACING_DELAY_SEC)

    log.info("=" * 65)
    log.info("DONE  -  %d succeeded,  %d failed,  %d total", succeeded, failed, total)
    log.info("Files saved to: %s", OUTPUT_DIR)
    log.info("=" * 65)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
