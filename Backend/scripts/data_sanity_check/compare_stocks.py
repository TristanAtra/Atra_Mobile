"""
Stock Data Comparison Engine - Phase 4 of Data Sanity Check
============================================================
Loads OHLCV parquet files from IBKR (reference), EODHD, and FMP,
then runs a comprehensive suite of accuracy and quality checks.

Outputs:
  - Detailed report to terminal
  - JSON report to reference_data/stock_comparison_report.json

Usage:
    python -m scripts.data_sanity_check.compare_stocks     (from Backend/)
"""

import json
import logging
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

# Use the project's own indicator functions for reproducibility tests
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from src.core.indicators import (
    calculate_atr,
    calculate_macd,
    calculate_rsi,
    calculate_sma,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("compare_stocks")

REF_DIR = Path(__file__).resolve().parent / "reference_data"
IBKR_DIR = REF_DIR / "ibkr"
EODHD_DIR = REF_DIR / "eodhd"
FMP_DIR = REF_DIR / "fmp"
TD_DIR = REF_DIR / "twelvedata"
PG_DIR = REF_DIR / "polygon"
AV_DIR = REF_DIR / "alphavantage"
REPORT_PATH = REF_DIR / "stock_comparison_report.json"

SOURCES = ["eodhd", "fmp", "twelvedata", "polygon", "alphavantage"]
SOURCE_DIRS = {
    "ibkr": IBKR_DIR,
    "eodhd": EODHD_DIR,
    "fmp": FMP_DIR,
    "twelvedata": TD_DIR,
    "polygon": PG_DIR,
    "alphavantage": AV_DIR,
}

# IBKR used "5mins" while eodhd/fmp used "5min"; handle both
IBKR_TF_ALIASES = {"5min": "5mins"}


# =============================================================================
#  1. DATA LOADING
# =============================================================================


def _find_parquet(source_dir: Path, symbol_stem: str, tf_label: str, wts: str) -> Path | None:
    """Find the parquet file, handling IBKR 5mins/5min alias."""
    base = f"{symbol_stem}_{tf_label}_{wts}.parquet"
    p = source_dir / base
    if p.exists():
        return p
    alias = IBKR_TF_ALIASES.get(tf_label)
    if alias:
        alt = source_dir / f"{symbol_stem}_{alias}_{wts}.parquet"
        if alt.exists():
            return alt
    return None


def load_trio(symbol_stem: str, tf_label: str, wts: str = "adjusted_last"):
    """
    Load a (symbol, timeframe) from all three sources.
    Returns dict {source_name: DataFrame or None}.
    """
    result = {}
    for src, sdir in SOURCE_DIRS.items():
        p = _find_parquet(sdir, symbol_stem, tf_label, wts)
        if p and p.exists():
            df = pd.read_parquet(p)
            if not isinstance(df.index, pd.DatetimeIndex):
                df.index = pd.to_datetime(df.index, utc=True)
            if df.index.tz is None:
                df.index = df.index.tz_localize("UTC")
            result[src] = df
        else:
            result[src] = None
    return result


def _discover_files():
    """
    Scan all non-IBKR source directories for parquet files and derive the
    union of (symbol_stem, tf_label, wts) keys.

    Filenames follow the pattern: {SYMBOL}_{tf}_{wts}.parquet
    where wts can be "adjusted_last" or "trades" (contains underscore).
    Known wts suffixes are matched from the end, remainder is sym_tf.
    """
    KNOWN_WTS = ["adjusted_last", "trades"]
    KNOWN_TF = ["1day", "1hour", "5min", "5mins", "1min"]
    seen = set()
    keys = []
    scan_dirs = [sdir for name, sdir in SOURCE_DIRS.items() if name != "ibkr"]
    for sdir in scan_dirs:
        if not sdir.exists():
            continue
        for p in sorted(sdir.glob("*.parquet")):
            stem = p.stem
            wts_found = None
            for w in KNOWN_WTS:
                if stem.endswith(f"_{w}"):
                    wts_found = w
                    stem = stem[: -(len(w) + 1)]
                    break
            if wts_found is None:
                continue
            tf_found = None
            for t in KNOWN_TF:
                if stem.endswith(f"_{t}"):
                    tf_found = t
                    stem = stem[: -(len(t) + 1)]
                    break
            if tf_found is None:
                continue
            key = (stem, tf_found, wts_found)
            if key not in seen:
                seen.add(key)
                keys.append(key)
    return keys


# =============================================================================
#  2. OHLCV ACCURACY CHECK (vs IBKR reference)
# =============================================================================


def ohlcv_accuracy(ibkr: pd.DataFrame, other: pd.DataFrame, source_name: str, label: str):
    """
    Compare other source against IBKR reference on the date-overlapping bars.
    Returns dict of metrics.
    """
    # Align by date (day-level for daily, exact timestamp for intraday)
    common = ibkr.index.intersection(other.index)
    if len(common) == 0:
        # Try aligning on date-only (strip time component)
        ibkr_dates = ibkr.index.normalize()
        other_dates = other.index.normalize()
        common_dates = ibkr_dates.intersection(other_dates)
        if len(common_dates) == 0:
            return {"overlap_bars": 0, "error": "no overlapping dates"}
        # Rebuild aligned frames using date-only match
        ib = ibkr.copy()
        ib["_date"] = ib.index.normalize()
        ot = other.copy()
        ot["_date"] = ot.index.normalize()
        ib = ib.drop_duplicates(subset="_date", keep="last").set_index("_date")
        ot = ot.drop_duplicates(subset="_date", keep="last").set_index("_date")
        common = ib.index.intersection(ot.index)
        ib_aligned = ib.loc[common]
        ot_aligned = ot.loc[common]
    else:
        ib_aligned = ibkr.loc[common]
        ot_aligned = other.loc[common]

    n = len(common)
    metrics = {
        "source": source_name,
        "label": label,
        "overlap_bars": n,
        "ibkr_total_bars": len(ibkr),
        "other_total_bars": len(other),
        "missing_in_other": len(ibkr) - n,
        "extra_in_other": len(other) - n,
    }

    for col in ("open", "high", "low", "close", "volume"):
        if col not in ib_aligned.columns or col not in ot_aligned.columns:
            continue
        ib_vals = ib_aligned[col].astype(float).values
        ot_vals = ot_aligned[col].astype(float).values
        denom = np.where(np.abs(ib_vals) > 1e-9, np.abs(ib_vals), 1.0)
        pct_diff = np.abs(ib_vals - ot_vals) / denom * 100.0
        metrics[f"{col}_mean_pct"] = float(np.nanmean(pct_diff))
        metrics[f"{col}_p95_pct"] = float(np.nanpercentile(pct_diff, 95))
        metrics[f"{col}_max_pct"] = float(np.nanmax(pct_diff))
        metrics[f"{col}_exact_match"] = int(np.sum(np.abs(ib_vals - ot_vals) < 1e-6))
        thresholds = {"lt_001": 0.01, "lt_01": 0.1, "lt_1": 1.0, "gt_1": 1.0}
        metrics[f"{col}_bars_lt_001pct"] = int(np.sum(pct_diff < 0.01))
        metrics[f"{col}_bars_001_01pct"] = int(np.sum((pct_diff >= 0.01) & (pct_diff < 0.1)))
        metrics[f"{col}_bars_01_1pct"] = int(np.sum((pct_diff >= 0.1) & (pct_diff < 1.0)))
        metrics[f"{col}_bars_gt_1pct"] = int(np.sum(pct_diff >= 1.0))

    return metrics


# =============================================================================
#  3. DATA QUALITY CHECKS (per source)
# =============================================================================


def data_quality(df: pd.DataFrame, source_name: str, label: str):
    """
    Run data quality checks on a single source's DataFrame.
    """
    n = len(df)
    m = {}
    m["source"] = source_name
    m["label"] = label
    m["total_bars"] = n

    for col in ("open", "high", "low", "close"):
        if col in df.columns:
            m[f"{col}_null_count"] = int(df[col].isna().sum())
            m[f"{col}_zero_count"] = int((df[col] == 0).sum())
            m[f"{col}_negative_count"] = int((df[col] < 0).sum())

    if "volume" in df.columns:
        m["volume_null_count"] = int(df["volume"].isna().sum())
        m["volume_zero_count"] = int((df["volume"] == 0).sum())
        m["volume_zero_pct"] = round(m["volume_zero_count"] / max(n, 1) * 100, 2)

    # OHLC integrity: low <= open,close <= high  and  low <= high
    if all(c in df.columns for c in ("open", "high", "low", "close")):
        o, h, l, c = df["open"], df["high"], df["low"], df["close"]
        m["ohlc_low_gt_high"] = int((l > h).sum())
        m["ohlc_open_gt_high"] = int((o > h + 1e-8).sum())
        m["ohlc_open_lt_low"] = int((o < l - 1e-8).sum())
        m["ohlc_close_gt_high"] = int((c > h + 1e-8).sum())
        m["ohlc_close_lt_low"] = int((c < l - 1e-8).sum())

    # Duplicate timestamps
    m["duplicate_timestamps"] = int(df.index.duplicated().sum())

    # Large single-bar moves (close-to-close > 10%)
    if "close" in df.columns and n > 1:
        pct_change = df["close"].pct_change(fill_method=None).abs()
        m["bars_gt_10pct_move"] = int((pct_change > 0.10).sum())
        m["max_single_bar_move_pct"] = round(float(pct_change.max()) * 100, 4)

    # --- Flat-bar detection ---
    if all(c in df.columns for c in ("open", "high", "low", "close")):
        o, h, l, c = (
            df["open"].astype(float),
            df["high"].astype(float),
            df["low"].astype(float),
            df["close"].astype(float),
        )
        flat_hl = (h == l) & h.notna() & l.notna()
        flat_ohlc = flat_hl & (o == h) & (c == h)
        m["flat_high_eq_low"] = int(flat_hl.sum())
        m["flat_ohlc_all_equal"] = int(flat_ohlc.sum())
        m["flat_pct"] = round(int(flat_hl.sum()) / max(n, 1) * 100, 2)
        # Narrow-spread anomaly: range < 5% of rolling 20-bar ATR
        if n >= 20:
            spread = h - l
            rolling_avg_spread = spread.rolling(20, min_periods=5).mean().shift(1)
            narrow = (spread < rolling_avg_spread * 0.05) & (spread >= 0) & rolling_avg_spread.notna()
            m["narrow_spread_anomaly"] = int(narrow.sum())
        # List timestamps of flat bars (up to 50)
        flat_timestamps = df.index[flat_hl].tolist()
        m["flat_bar_timestamps"] = [str(ts) for ts in flat_timestamps[:50]]

    return m


# =============================================================================
#  3b. NULL ANALYSIS & FLAT-BAR CROSS-REFERENCE (vs IBKR)
# =============================================================================


def null_and_flat_crossref(ibkr: pd.DataFrame, other: pd.DataFrame, source_name: str, label: str):
    """
    Deep analysis of nulls and flat bars in 'other' source,
    cross-referenced against IBKR to determine if they are data errors.
    """
    m = {"source": source_name, "label": label}
    if other is None or other.empty:
        m["error"] = "no data"
        return m
    n = len(other)
    ohlc_cols = ["open", "high", "low", "close"]
    if not all(c in other.columns for c in ohlc_cols):
        m["error"] = "missing OHLC columns"
        return m

    o, h, l, c = (other[col].astype(float) for col in ohlc_cols)

    # --- Null analysis ---
    any_null = o.isna() | h.isna() | l.isna() | c.isna()
    m["total_bars"] = n
    m["bars_with_any_null"] = int(any_null.sum())
    m["null_pct"] = round(int(any_null.sum()) / max(n, 1) * 100, 2)
    null_timestamps = other.index[any_null].tolist()
    m["null_timestamps"] = [str(ts) for ts in null_timestamps[:50]]

    # --- Flat bar analysis ---
    flat_hl = (h == l) & h.notna() & l.notna()
    flat_ohlc = flat_hl & (o == h) & (c == h)
    m["flat_high_eq_low"] = int(flat_hl.sum())
    m["flat_ohlc_all_equal"] = int(flat_ohlc.sum())
    flat_timestamps = other.index[flat_hl].tolist()
    m["flat_bar_timestamps"] = [str(ts) for ts in flat_timestamps[:50]]

    # --- Cross-reference against IBKR ---
    if ibkr is None or ibkr.empty:
        m["crossref_available"] = False
        return m
    m["crossref_available"] = True

    # Align on date for daily, exact timestamp for intraday
    ib = ibkr.copy()
    ot = other.copy()
    # Try exact timestamp match first
    common = ib.index.intersection(ot.index)
    if len(common) < 5:
        ib["_d"] = ib.index.normalize()
        ot["_d"] = ot.index.normalize()
        ib = ib.drop_duplicates(subset="_d", keep="last").set_index("_d")
        ot = ot.drop_duplicates(subset="_d", keep="last").set_index("_d")
        common = ib.index.intersection(ot.index)

    if len(common) == 0:
        m["crossref_overlap"] = 0
        return m
    m["crossref_overlap"] = len(common)

    ib_a = ib.loc[common]
    ot_a = ot.loc[common]

    # Null in other but real data in IBKR
    ot_null_mask = ot_a[ohlc_cols].isna().any(axis=1)
    ib_valid_mask = ib_a[ohlc_cols].notna().all(axis=1)
    null_but_ibkr_has_data = ot_null_mask & ib_valid_mask
    m["null_where_ibkr_has_data"] = int(null_but_ibkr_has_data.sum())
    m["null_confirmed_gap_timestamps"] = [str(ts) for ts in common[null_but_ibkr_has_data][:30]]

    # Flat in other but NOT flat in IBKR
    ot_flat = (ot_a["high"].astype(float) == ot_a["low"].astype(float)) & ot_a["high"].notna()
    ib_flat = (ib_a["high"].astype(float) == ib_a["low"].astype(float)) & ib_a["high"].notna()
    ib_spread = (ib_a["high"].astype(float) - ib_a["low"].astype(float)).abs()
    false_flat = ot_flat & (~ib_flat)
    m["flat_in_other_not_ibkr"] = int(false_flat.sum())
    if false_flat.sum() > 0:
        # How much spread did IBKR actually show?
        ibkr_real_spread = ib_spread[false_flat]
        m["false_flat_ibkr_avg_spread"] = round(float(ibkr_real_spread.mean()), 4)
        m["false_flat_ibkr_max_spread"] = round(float(ibkr_real_spread.max()), 4)
    m["false_flat_timestamps"] = [str(ts) for ts in common[false_flat][:30]]

    # Summary: what IBKR price was vs what other showed on flat bars
    if false_flat.sum() > 0:
        samples = []
        for ts in common[false_flat][:10]:
            samples.append(
                {
                    "timestamp": str(ts),
                    "ibkr": {c: round(float(ib_a.loc[ts, c]), 4) for c in ohlc_cols if c in ib_a.columns},
                    source_name: {c: round(float(ot_a.loc[ts, c]), 4) for c in ohlc_cols if c in ot_a.columns},
                }
            )
        m["false_flat_samples"] = samples

    return m


# =============================================================================
#  4. SPLIT / DIVIDEND ADJUSTMENT CHECK
# =============================================================================


def adjustment_check(
    ibkr_adj: pd.DataFrame,
    ibkr_raw: pd.DataFrame,
    other_adj: pd.DataFrame,
    other_raw: pd.DataFrame | None,
    source_name: str,
    label: str,
):
    """
    Compare adjustment ratios between IBKR and another source.
    Ratio = adjusted_close / raw_close per bar.
    """
    if ibkr_adj is None or ibkr_raw is None:
        return {"source": source_name, "label": label, "error": "missing IBKR adj or raw"}
    if other_adj is None:
        return {"source": source_name, "label": label, "error": "missing other adjusted data"}

    # Compute IBKR ratio
    ib_adj_d = ibkr_adj.copy()
    ib_raw_d = ibkr_raw.copy()
    ib_adj_d["_date"] = ib_adj_d.index.normalize()
    ib_raw_d["_date"] = ib_raw_d.index.normalize()
    ib_adj_d = ib_adj_d.drop_duplicates(subset="_date", keep="last").set_index("_date")
    ib_raw_d = ib_raw_d.drop_duplicates(subset="_date", keep="last").set_index("_date")
    common_ib = ib_adj_d.index.intersection(ib_raw_d.index)
    if len(common_ib) == 0:
        return {"source": source_name, "label": label, "error": "no overlap between IBKR adj/raw"}
    ibkr_ratio = ib_adj_d.loc[common_ib, "close"] / ib_raw_d.loc[common_ib, "close"].replace(0, np.nan)

    # Align other_adj with ibkr ratio dates
    ot = other_adj.copy()
    ot["_date"] = ot.index.normalize()
    ot = ot.drop_duplicates(subset="_date", keep="last").set_index("_date")

    if other_raw is not None and not other_raw.empty:
        otr = other_raw.copy()
        otr["_date"] = otr.index.normalize()
        otr = otr.drop_duplicates(subset="_date", keep="last").set_index("_date")
        common_ot = ot.index.intersection(otr.index)
        other_ratio = ot.loc[common_ot, "close"] / otr.loc[common_ot, "close"].replace(0, np.nan)
    else:
        other_ratio = None

    # Compare ratios on overlapping dates
    m = {"source": source_name, "label": label}
    m["ibkr_has_adjustment"] = bool((ibkr_ratio - 1.0).abs().max() > 0.001)

    if other_ratio is not None:
        common = ibkr_ratio.index.intersection(other_ratio.index)
        if len(common) > 0:
            delta = (ibkr_ratio.loc[common] - other_ratio.loc[common]).abs()
            m["ratio_overlap_bars"] = len(common)
            m["ratio_mean_delta"] = round(float(delta.mean()), 6)
            m["ratio_max_delta"] = round(float(delta.max()), 6)
            m["ratios_match"] = bool(delta.max() < 0.001)
        else:
            m["ratio_overlap_bars"] = 0
            m["ratios_match"] = None
    else:
        m["other_raw_available"] = False
        # Compare adj close values directly
        common_dates = ibkr_ratio.index.intersection(ot.index)
        if len(common_dates) > 0:
            ib_close = ib_adj_d.loc[common_dates, "close"]
            ot_close = ot.loc[common_dates, "close"]
            pct_diff = (ib_close - ot_close).abs() / ib_close.replace(0, np.nan) * 100
            m["adj_close_mean_pct_diff"] = round(float(pct_diff.mean()), 4)
            m["adj_close_max_pct_diff"] = round(float(pct_diff.max()), 4)

    # Continuity: check for sudden jumps in adjusted close > 5% that aren't in raw
    if "close" in ibkr_adj.columns:
        adj_pct = ibkr_adj["close"].pct_change().abs()
        raw_pct = ibkr_raw["close"].pct_change().abs() if ibkr_raw is not None else adj_pct
        m["ibkr_adj_max_jump_pct"] = round(float(adj_pct.max()) * 100, 4)
        m["ibkr_raw_max_jump_pct"] = round(float(raw_pct.max()) * 100, 4)

    return m


# =============================================================================
#  5. INDICATOR REPRODUCIBILITY
# =============================================================================


def indicator_reproducibility(ibkr: pd.DataFrame, other: pd.DataFrame, source_name: str, label: str):
    """
    Compute RSI(14), SMA(50), MACD(12,26,9), ATR(14) on overlapping data
    from both sources and compare.
    """
    # Align
    common = ibkr.index.intersection(other.index)
    if len(common) < 50:
        # Fall back to date-level alignment
        ib = ibkr.copy()
        ib["_date"] = ib.index.normalize()
        ot = other.copy()
        ot["_date"] = ot.index.normalize()
        ib = ib.drop_duplicates(subset="_date", keep="last").set_index("_date")
        ot = ot.drop_duplicates(subset="_date", keep="last").set_index("_date")
        common = ib.index.intersection(ot.index)
        if len(common) < 50:
            return {"source": source_name, "label": label, "error": "insufficient overlap (<50 bars)"}
    else:
        ib = ibkr.loc[common]
        ot = other.loc[common]
        common = ib.index  # already aligned

    ib_close = ib.loc[common, "close"].astype(float)
    ot_close = ot.loc[common, "close"].astype(float)

    results = {"source": source_name, "label": label, "overlap_bars": len(common)}

    # --- RSI(14) ---
    ib_rsi = calculate_rsi(ib_close, 14)
    ot_rsi = calculate_rsi(ot_close, 14)
    valid = ib_rsi.notna() & ot_rsi.notna()
    if valid.sum() > 0:
        delta = (ib_rsi[valid] - ot_rsi[valid]).abs()
        results["rsi14_mean_delta"] = round(float(delta.mean()), 4)
        results["rsi14_max_delta"] = round(float(delta.max()), 4)
        # Signal agreement: both cross 30 from below at same bar
        ib_cross_30 = (ib_rsi.shift(1) < 30) & (ib_rsi >= 30)
        ot_cross_30 = (ot_rsi.shift(1) < 30) & (ot_rsi >= 30)
        ib_cross_70 = (ib_rsi.shift(1) > 70) & (ib_rsi <= 70)
        ot_cross_70 = (ot_rsi.shift(1) > 70) & (ot_rsi <= 70)
        agree_30 = (ib_cross_30 == ot_cross_30).sum()
        agree_70 = (ib_cross_70 == ot_cross_70).sum()
        total_bars = valid.sum()
        results["rsi_signal_agreement_pct"] = round(float((agree_30 + agree_70) / (2 * total_bars) * 100), 2)
        results["rsi_oversold_signals_ibkr"] = int(ib_cross_30.sum())
        results["rsi_oversold_signals_other"] = int(ot_cross_30.sum())

    # --- SMA(50) crossover with SMA(20) ---
    ib_sma20 = calculate_sma(ib_close, 20)
    ib_sma50 = calculate_sma(ib_close, 50)
    ot_sma20 = calculate_sma(ot_close, 20)
    ot_sma50 = calculate_sma(ot_close, 50)
    valid_sma = ib_sma50.notna() & ot_sma50.notna()
    if valid_sma.sum() > 0:
        delta_50 = (ib_sma50[valid_sma] - ot_sma50[valid_sma]).abs()
        denom = ib_sma50[valid_sma].abs().replace(0, np.nan)
        results["sma50_mean_pct_delta"] = round(float((delta_50 / denom * 100).mean()), 4)
        results["sma50_max_pct_delta"] = round(float((delta_50 / denom * 100).max()), 4)
        # Golden cross agreement
        ib_gc = (ib_sma20.shift(1) <= ib_sma50.shift(1)) & (ib_sma20 > ib_sma50)
        ot_gc = (ot_sma20.shift(1) <= ot_sma50.shift(1)) & (ot_sma20 > ot_sma50)
        results["sma_cross_signals_ibkr"] = int(ib_gc.sum())
        results["sma_cross_signals_other"] = int(ot_gc.sum())
        agree = (ib_gc == ot_gc).sum()
        results["sma_cross_agreement_pct"] = round(float(agree / valid_sma.sum() * 100), 2)

    # --- MACD(12,26,9) ---
    ib_macd, ib_sig, _ = calculate_macd(ib_close, 12, 26, 9)
    ot_macd, ot_sig, _ = calculate_macd(ot_close, 12, 26, 9)
    valid_macd = ib_macd.notna() & ot_macd.notna()
    if valid_macd.sum() > 0:
        delta_m = (ib_macd[valid_macd] - ot_macd[valid_macd]).abs()
        results["macd_line_mean_delta"] = round(float(delta_m.mean()), 4)
        results["macd_line_max_delta"] = round(float(delta_m.max()), 4)
        ib_mx = (ib_macd.shift(1) <= ib_sig.shift(1)) & (ib_macd > ib_sig)
        ot_mx = (ot_macd.shift(1) <= ot_sig.shift(1)) & (ot_macd > ot_sig)
        results["macd_cross_signals_ibkr"] = int(ib_mx.sum())
        results["macd_cross_signals_other"] = int(ot_mx.sum())
        agree = (ib_mx == ot_mx).sum()
        results["macd_cross_agreement_pct"] = round(float(agree / valid_macd.sum() * 100), 2)

    # --- ATR(14) ---
    ib_has_hlc = all(c in ib.columns for c in ("high", "low", "close"))
    ot_has_hlc = all(c in ot.columns for c in ("high", "low", "close"))
    if ib_has_hlc and ot_has_hlc:
        ib_atr = calculate_atr(ib.loc[common, ["high", "low", "close"]].astype(float), 14)
        ot_atr = calculate_atr(ot.loc[common, ["high", "low", "close"]].astype(float), 14)
        valid_atr = ib_atr.notna() & ot_atr.notna()
        if valid_atr.sum() > 0:
            d = (ib_atr[valid_atr] - ot_atr[valid_atr]).abs()
            denom = ib_atr[valid_atr].abs().replace(0, np.nan)
            results["atr14_mean_pct_delta"] = round(float((d / denom * 100).mean()), 4)
            results["atr14_max_pct_delta"] = round(float((d / denom * 100).max()), 4)

    return results


# =============================================================================
#  6. REPORT FORMATTING
# =============================================================================


def _rating(mean_pct: float) -> str:
    if mean_pct < 0.005:
        return "EXCELLENT"
    if mean_pct < 0.05:
        return "GOOD"
    if mean_pct < 0.5:
        return "FAIR"
    return "POOR"


def print_section(title: str):
    log.info("")
    log.info("=" * 72)
    log.info("  %s", title)
    log.info("=" * 72)


def print_accuracy_summary(results: list[dict]):
    """Print a summary table of close-price accuracy across all symbols."""
    print_section("CLOSE PRICE ACCURACY vs IBKR (reference)")
    header = f"  {'Symbol':<12} {'TF':<8} {'Source':<8} {'Bars':>5} {'Mean%':>8} {'P95%':>8} {'Max%':>8} {'Rating':<10}"
    log.info(header)
    log.info("  " + "-" * 70)
    for r in sorted(results, key=lambda x: (x.get("label", ""), x.get("source", ""))):
        if "close_mean_pct" not in r:
            continue
        log.info(
            "  %-12s %-8s %-8s %5d %8.4f %8.4f %8.4f %-10s",
            r["label"].split("_")[0] if "_" in r["label"] else r["label"],
            r["label"].split("_")[-1] if "_" in r["label"] else "1day",
            r["source"],
            r["overlap_bars"],
            r["close_mean_pct"],
            r["close_p95_pct"],
            r["close_max_pct"],
            _rating(r["close_mean_pct"]),
        )


def print_quality_summary(results: list[dict]):
    """Print data quality summary."""
    print_section("DATA QUALITY")
    header = f"  {'Source':<8} {'Symbol':<12} {'Bars':>5} {'NullO':>5} {'ZeroO':>5} {'ZeroV':>5} {'L>H':>4} {'Dups':>4} {'FlatHL':>6} {'FlatAll':>7} {'Narrw':>5} {'MaxMv%':>8}"
    log.info(header)
    log.info("  " + "-" * 90)
    for r in sorted(results, key=lambda x: (x.get("source", ""), x.get("label", ""))):
        log.info(
            "  %-8s %-12s %5d %5d %5d %5d %4d %4d %6d %7d %5s %8s",
            r.get("source", ""),
            r.get("label", "")[:12],
            r.get("total_bars", 0),
            r.get("open_null_count", 0),
            r.get("open_zero_count", 0),
            r.get("volume_zero_count", 0),
            r.get("ohlc_low_gt_high", 0),
            r.get("duplicate_timestamps", 0),
            r.get("flat_high_eq_low", 0),
            r.get("flat_ohlc_all_equal", 0),
            str(r.get("narrow_spread_anomaly", "")),
            str(r.get("max_single_bar_move_pct", "")),
        )


def print_flat_null_crossref(results: list[dict]):
    """Print flat-bar and null cross-reference analysis."""
    print_section("NULL & FLAT-BAR CROSS-REFERENCE vs IBKR")
    header = f"  {'Source':<8} {'Symbol':<12} {'Bars':>5} {'Nulls':>5} {'Null%':>6} {'FlatHL':>6} {'FlatOK':>6} {'FalsFlat':>8} {'NullIBKR':>8}"
    log.info(header)
    log.info("  " + "-" * 80)
    for r in sorted(results, key=lambda x: (x.get("source", ""), x.get("label", ""))):
        if "error" in r:
            log.info("  %-8s %-12s  ERROR: %s", r.get("source", ""), r.get("label", ""), r["error"])
            continue
        log.info(
            "  %-8s %-12s %5d %5d %6.1f %6d %6d %8d %8d",
            r.get("source", ""),
            r.get("label", "")[:12],
            r.get("total_bars", 0),
            r.get("bars_with_any_null", 0),
            r.get("null_pct", 0),
            r.get("flat_high_eq_low", 0),
            r.get("flat_ohlc_all_equal", 0),
            r.get("flat_in_other_not_ibkr", 0),
            r.get("null_where_ibkr_has_data", 0),
        )

    # Print false-flat samples for context
    samples_printed = False
    for r in results:
        samples = r.get("false_flat_samples", [])
        if samples and not samples_printed:
            log.info("")
            log.info("  FALSE-FLAT SAMPLE COMPARISON (other says flat, IBKR shows real spread):")
            log.info("  " + "-" * 60)
            samples_printed = True
        for s in samples[:5]:
            ibkr_vals = s.get("ibkr", {})
            src_vals = s.get(r.get("source", ""), {})
            if not src_vals:
                src_key = [k for k in s if k not in ("timestamp", "ibkr")]
                src_vals = s.get(src_key[0], {}) if src_key else {}
            log.info("  %s  %s", r.get("source", ""), s["timestamp"])
            log.info(
                "    IBKR:  O=%.2f H=%.2f L=%.2f C=%.2f  spread=%.4f",
                ibkr_vals.get("open", 0),
                ibkr_vals.get("high", 0),
                ibkr_vals.get("low", 0),
                ibkr_vals.get("close", 0),
                ibkr_vals.get("high", 0) - ibkr_vals.get("low", 0),
            )
            log.info(
                "    %-6s O=%.2f H=%.2f L=%.2f C=%.2f  spread=%.4f",
                r.get("source", ""),
                src_vals.get("open", 0),
                src_vals.get("high", 0),
                src_vals.get("low", 0),
                src_vals.get("close", 0),
                src_vals.get("high", 0) - src_vals.get("low", 0),
            )

    # Aggregated summary per source
    log.info("")
    for src in SOURCES:
        src_res = [r for r in results if r.get("source") == src and "error" not in r]
        if not src_res:
            continue
        total_bars = sum(r.get("total_bars", 0) for r in src_res)
        total_null = sum(r.get("bars_with_any_null", 0) for r in src_res)
        total_flat = sum(r.get("flat_high_eq_low", 0) for r in src_res)
        total_false_flat = sum(r.get("flat_in_other_not_ibkr", 0) for r in src_res)
        total_null_ibkr = sum(r.get("null_where_ibkr_has_data", 0) for r in src_res)
        log.info(
            "  %s TOTALS: %d bars | %d nulls (%.1f%%) | %d flat | %d false-flat | %d nulls-where-IBKR-has-data",
            src.upper(),
            total_bars,
            total_null,
            total_null / max(total_bars, 1) * 100,
            total_flat,
            total_false_flat,
            total_null_ibkr,
        )


def print_adjustment_summary(results: list[dict]):
    """Print split/dividend adjustment comparison."""
    print_section("SPLIT / DIVIDEND ADJUSTMENT")
    for r in results:
        if "error" in r:
            log.info("  %-8s %-12s  ERROR: %s", r.get("source", ""), r.get("label", ""), r["error"])
            continue
        match_str = "MATCH" if r.get("ratios_match") else "MISMATCH" if r.get("ratios_match") is False else "N/A"
        log.info(
            "  %-8s %-12s  adj=%s  ratio_delta=%.6f (max)  %s",
            r.get("source", ""),
            r.get("label", ""),
            r.get("ibkr_has_adjustment", "?"),
            r.get("ratio_max_delta", r.get("adj_close_max_pct_diff", 0)),
            match_str,
        )


def print_indicator_summary(results: list[dict]):
    """Print indicator reproducibility summary."""
    print_section("INDICATOR REPRODUCIBILITY vs IBKR")
    for r in results:
        if "error" in r:
            log.info("  %-8s %-12s  %s", r.get("source", ""), r.get("label", ""), r["error"])
            continue
        log.info("  %-8s %-12s  bars=%d", r.get("source", ""), r.get("label", ""), r.get("overlap_bars", 0))
        if "rsi14_mean_delta" in r:
            log.info(
                "    RSI(14):   mean_delta=%.4f  max=%.4f  signal_agree=%.1f%%  signals(ibkr=%d, other=%d)",
                r["rsi14_mean_delta"],
                r["rsi14_max_delta"],
                r.get("rsi_signal_agreement_pct", 0),
                r.get("rsi_oversold_signals_ibkr", 0),
                r.get("rsi_oversold_signals_other", 0),
            )
        if "sma50_mean_pct_delta" in r:
            log.info(
                "    SMA(50):   mean_pct=%.4f%%  max_pct=%.4f%%  cross_agree=%.1f%%  crosses(ibkr=%d, other=%d)",
                r["sma50_mean_pct_delta"],
                r["sma50_max_pct_delta"],
                r.get("sma_cross_agreement_pct", 0),
                r.get("sma_cross_signals_ibkr", 0),
                r.get("sma_cross_signals_other", 0),
            )
        if "macd_line_mean_delta" in r:
            log.info(
                "    MACD:      mean_delta=%.4f  max=%.4f  cross_agree=%.1f%%  crosses(ibkr=%d, other=%d)",
                r["macd_line_mean_delta"],
                r["macd_line_max_delta"],
                r.get("macd_cross_agreement_pct", 0),
                r.get("macd_cross_signals_ibkr", 0),
                r.get("macd_cross_signals_other", 0),
            )
        if "atr14_mean_pct_delta" in r:
            log.info(
                "    ATR(14):   mean_pct=%.4f%%  max_pct=%.4f%%", r["atr14_mean_pct_delta"], r["atr14_max_pct_delta"]
            )


def print_overall_verdict(accuracy_results, quality_results, indicator_results, crossref_results=None):
    """Print overall pass/fail verdict."""
    print_section("OVERALL VERDICT")

    for src in SOURCES:
        src_acc = [r for r in accuracy_results if r.get("source") == src and "close_mean_pct" in r]
        if not src_acc:
            log.info("  %s: NO DATA", src.upper())
            continue

        avg_close_mean = np.mean([r["close_mean_pct"] for r in src_acc])
        max_close_max = max(r["close_max_pct"] for r in src_acc)
        src_qual = [r for r in quality_results if r.get("source") == src]
        total_integrity = sum(r.get("ohlc_low_gt_high", 0) for r in src_qual)
        total_flat = sum(r.get("flat_high_eq_low", 0) for r in src_qual)
        total_bars_qual = sum(r.get("total_bars", 0) for r in src_qual)
        flat_pct = total_flat / max(total_bars_qual, 1) * 100
        src_ind = [r for r in indicator_results if r.get("source") == src and "rsi_signal_agreement_pct" in r]
        avg_rsi_agree = np.mean([r["rsi_signal_agreement_pct"] for r in src_ind]) if src_ind else 0

        # Cross-reference metrics
        total_false_flat = 0
        total_null_ibkr = 0
        null_pct = 0
        if crossref_results:
            src_xref = [r for r in crossref_results if r.get("source") == src and "error" not in r]
            total_false_flat = sum(r.get("flat_in_other_not_ibkr", 0) for r in src_xref)
            total_null_ibkr = sum(r.get("null_where_ibkr_has_data", 0) for r in src_xref)
            total_nulls = sum(r.get("bars_with_any_null", 0) for r in src_xref)
            total_bars_xref = sum(r.get("total_bars", 0) for r in src_xref)
            null_pct = total_nulls / max(total_bars_xref, 1) * 100

        # Stricter verdict that accounts for flat bars and nulls
        if avg_close_mean < 0.05 and max_close_max < 1.0 and total_integrity == 0 and flat_pct < 0.5 and null_pct < 1.0:
            verdict = "PASS"
        elif avg_close_mean < 0.5 and max_close_max < 5.0 and flat_pct < 2.0 and null_pct < 5.0:
            verdict = "PASS WITH WARNINGS"
        else:
            verdict = "FAIL"

        log.info("")
        log.info("  %s:", src.upper())
        log.info("    Close accuracy (avg mean%%):     %.4f%%  [%s]", avg_close_mean, _rating(avg_close_mean))
        log.info("    Close accuracy (worst max%%):    %.4f%%", max_close_max)
        log.info("    OHLC integrity violations:      %d", total_integrity)
        log.info("    Flat bars (H==L):               %d / %d  (%.2f%%)", total_flat, total_bars_qual, flat_pct)
        log.info("    Null bars:                      %.1f%%", null_pct)
        log.info("    False-flat (flat here, not IBKR): %d", total_false_flat)
        log.info("    Nulls where IBKR has data:      %d", total_null_ibkr)
        if src_ind:
            log.info("    RSI signal agreement (avg):     %.1f%%", avg_rsi_agree)
        log.info("    --> VERDICT: %s", verdict)


# =============================================================================
#  MAIN
# =============================================================================


def main():
    log.info("=" * 72)
    log.info("  STOCK DATA COMPARISON ENGINE - IBKR vs EODHD vs FMP")
    log.info("=" * 72)

    keys = _discover_files()
    log.info("Discovered %d (symbol, tf, wts) combinations to compare", len(keys))

    accuracy_results = []
    quality_results = []
    adjustment_results = []
    indicator_results = []
    crossref_results = []

    # Stocks that have both adjusted + raw for adjustment check
    adj_stocks = {"NVDA", "AMZN", "GE", "T"}

    for sym, tf, wts in keys:
        label = f"{sym}_{tf}"
        trio = load_trio(sym, tf, wts)
        ibkr_df = trio.get("ibkr")

        if ibkr_df is None:
            log.warning("  SKIP %s - no IBKR reference data", label)
            continue

        # --- Quality check on all sources ---
        for src_name, df in trio.items():
            if df is not None and not df.empty:
                qr = data_quality(df, src_name, label)
                quality_results.append(qr)

        # --- Accuracy check (eodhd & fmp vs ibkr) ---
        for src_name in SOURCES:
            df = trio.get(src_name)
            if df is None or df.empty:
                continue
            ar = ohlcv_accuracy(ibkr_df, df, src_name, label)
            accuracy_results.append(ar)

        # --- Null & flat-bar cross-reference (eodhd & fmp vs ibkr) ---
        for src_name in SOURCES:
            df = trio.get(src_name)
            if df is None or df.empty:
                continue
            xr = null_and_flat_crossref(ibkr_df, df, src_name, label)
            crossref_results.append(xr)

        # --- Indicator reproducibility (only for adjusted daily) ---
        if wts == "adjusted_last" and tf == "1day":
            for src_name in SOURCES:
                df = trio.get(src_name)
                if df is None or df.empty:
                    continue
                ir = indicator_reproducibility(ibkr_df, df, src_name, label)
                indicator_results.append(ir)

        # --- Adjustment check (stocks with both adj + raw) ---
        if wts == "adjusted_last" and tf == "1day" and sym in adj_stocks:
            trio_raw = load_trio(sym, tf, "trades")
            ibkr_raw = trio_raw.get("ibkr")
            for src_name in SOURCES:
                other_adj = trio.get(src_name)
                other_raw = trio_raw.get(src_name)
                if other_adj is None:
                    continue
                ac = adjustment_check(ibkr_df, ibkr_raw, other_adj, other_raw, src_name, label)
                adjustment_results.append(ac)

    # --- Print reports ---
    print_accuracy_summary(accuracy_results)
    print_quality_summary(quality_results)
    print_flat_null_crossref(crossref_results)
    print_adjustment_summary(adjustment_results)
    print_indicator_summary(indicator_results)
    print_overall_verdict(accuracy_results, quality_results, indicator_results, crossref_results)

    # --- Save JSON ---
    report = {
        "generated_at": datetime.utcnow().isoformat(),
        "accuracy": accuracy_results,
        "quality": quality_results,
        "null_flat_crossref": crossref_results,
        "adjustments": adjustment_results,
        "indicators": indicator_results,
    }

    def _convert(o):
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        return str(o)

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(REPORT_PATH, "w") as f:
        json.dump(report, f, indent=2, default=_convert)

    log.info("")
    log.info("Full JSON report saved to: %s", REPORT_PATH)
    log.info("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
