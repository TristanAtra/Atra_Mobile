"""
Market context builder for LLM analysis.

Converts OHLCV DataFrames into structured text that the LLM can
interpret.  All indicator math is delegated to ``src/core/indicators.py``
— this module only formats the results.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

import pandas as pd

from src.core.indicators import (
    calculate_atr,
    calculate_bollinger,
    calculate_ema,
    calculate_macd,
    calculate_rsi,
    calculate_sma,
)
from src.models.news_schemas import NewsArticle

logger = logging.getLogger(__name__)


def prepare_market_context(
    df: pd.DataFrame,
    symbol: str,
    timeframe: str,
    *,
    recent_bars: int = 10,
    news_articles: list[NewsArticle] | None = None,
) -> str:
    """Build a structured text summary of market conditions for the LLM.

    Sections: price action, trend, momentum, volatility, key levels,
    price structure, and (optionally) recent news.  Each section uses
    existing indicator functions so no math is duplicated.

    Args:
        df: OHLCV DataFrame.
        symbol: Trading symbol.
        timeframe: Chart timeframe.
        recent_bars: Number of recent bars to include in the price action table.
        news_articles: Optional news articles to include in the context.
    """
    if df.empty:
        return f"No data available for {symbol} ({timeframe})."

    close = df["close"]
    current_price = float(close.iloc[-1])

    sections = [
        f"=== MARKET CONTEXT: {symbol} ({timeframe}) ===",
        f"Bars: {len(df)} | Latest: {df.index[-1]}",
        f"Current Price: {_fmt(current_price)}",
        "",
        _price_action_section(df, recent_bars=recent_bars),
        _trend_section(close, current_price),
        _momentum_section(close),
        _volatility_section(df, close, current_price),
        _key_levels_section(df, current_price),
        _price_structure_section(df),
        _volume_analysis_section(df),
        _rate_of_change_section(close),
        _candle_analysis_section(df),
    ]

    if news_articles:
        sections.append(_news_section(news_articles))

    return "\n".join(sections)


# ---------------------------------------------------------------------------
# Private section builders
# ---------------------------------------------------------------------------


def _price_action_section(df: pd.DataFrame, *, recent_bars: int = 10) -> str:
    """Last N bars of OHLCV formatted as a compact table."""
    n = min(recent_bars, len(df))
    recent = df.tail(n)
    lines = [f"--- RECENT PRICE ACTION (last {n} bars) ---"]
    lines.append("Date | Open | High | Low | Close | Volume")
    for idx, row in recent.iterrows():
        date_str = idx.strftime("%Y-%m-%d") if hasattr(idx, "strftime") else str(idx)
        vol = _fmt(row["volume"], 0) if "volume" in row.index else "N/A"
        lines.append(
            f"{date_str} | {_fmt(row['open'])} | {_fmt(row['high'])} | "
            f"{_fmt(row['low'])} | {_fmt(row['close'])} | {vol}"
        )
    return "\n".join(lines)


def _trend_section(close: pd.Series, current_price: float) -> str:
    """SMA(20), SMA(50), EMA(21) with price-relative positioning."""
    lines = ["\n--- TREND INDICATORS ---"]

    indicators: list[tuple[str, pd.Series]] = [
        ("SMA(20)", calculate_sma(close, 20)),
        ("SMA(50)", calculate_sma(close, 50)),
        ("EMA(21)", calculate_ema(close, 21)),
    ]

    for label, series in indicators:
        value = _safe_last(series)
        if value is None:
            lines.append(f"{label}: insufficient data")
            continue

        pct_diff = ((current_price - value) / value) * 100
        position = "above" if pct_diff > 0 else "below"

        lookback_value = _safe_at(series, -10)
        if lookback_value is not None:
            direction = "rising" if value > lookback_value else "falling"
        else:
            direction = "N/A"

        lines.append(f"{label}: {_fmt(value)} | Price {_fmt(abs(pct_diff))}% {position} | {direction}")

    return "\n".join(lines)


def _momentum_section(close: pd.Series) -> str:
    """RSI(14) and MACD(12,26,9) with key thresholds."""
    lines = ["\n--- MOMENTUM ---"]

    rsi = calculate_rsi(close, period=14)
    rsi_val = _safe_last(rsi)
    if rsi_val is not None:
        if rsi_val >= 70:
            zone = "OVERBOUGHT"
        elif rsi_val <= 30:
            zone = "OVERSOLD"
        else:
            zone = "neutral"

        rsi_prev = _safe_at(rsi, -5)
        rsi_dir = ""
        if rsi_prev is not None:
            rsi_dir = " | rising" if rsi_val > rsi_prev else " | falling"
        lines.append(f"RSI(14): {_fmt(rsi_val)} ({zone}){rsi_dir}")
    else:
        lines.append("RSI(14): insufficient data")

    macd_line, signal_line, histogram = calculate_macd(close)
    macd_val = _safe_last(macd_line)
    signal_val = _safe_last(signal_line)
    hist_val = _safe_last(histogram)

    if macd_val is not None and signal_val is not None and hist_val is not None:
        crossover = "above signal (bullish)" if macd_val > signal_val else "below signal (bearish)"
        hist_dir = "expanding" if abs(hist_val) > abs(_safe_at(histogram, -3) or 0) else "contracting"
        lines.append(
            f"MACD(12,26,9): {_fmt(macd_val, 4)} | Signal: {_fmt(signal_val, 4)} | "
            f"Histogram: {_fmt(hist_val, 4)} ({hist_dir}) | {crossover}"
        )
    else:
        lines.append("MACD(12,26,9): insufficient data")

    return "\n".join(lines)


def _volatility_section(
    df: pd.DataFrame,
    close: pd.Series,
    current_price: float,
) -> str:
    """Bollinger Bands position and ATR as percentage of price."""
    lines = ["\n--- VOLATILITY ---"]

    upper, middle, lower = calculate_bollinger(close, period=20, std_dev=2.0)
    upper_val = _safe_last(upper)
    lower_val = _safe_last(lower)
    middle_val = _safe_last(middle)

    if upper_val is not None and lower_val is not None and middle_val is not None:
        band_width = upper_val - lower_val
        if band_width > 0:
            band_pct = ((current_price - lower_val) / band_width) * 100
        else:
            band_pct = 50.0

        bw_prev_upper = _safe_at(upper, -10)
        bw_prev_lower = _safe_at(lower, -10)
        if bw_prev_upper is not None and bw_prev_lower is not None:
            prev_width = bw_prev_upper - bw_prev_lower
            bw_change = "expanding" if band_width > prev_width else "contracting"
        else:
            bw_change = "N/A"

        lines.append(f"Bollinger(20,2): Upper {_fmt(upper_val)} | Middle {_fmt(middle_val)} | Lower {_fmt(lower_val)}")
        lines.append(f"  Band position: {_fmt(band_pct)}% (0=lower, 100=upper) | Bands {bw_change}")
    else:
        lines.append("Bollinger(20,2): insufficient data")

    atr = calculate_atr(df, period=14)
    atr_val = _safe_last(atr)
    if atr_val is not None:
        atr_pct = (atr_val / current_price) * 100
        atr_prev = _safe_at(atr, -10)
        if atr_prev is not None:
            atr_trend = "increasing" if atr_val > atr_prev else "decreasing"
        else:
            atr_trend = "N/A"
        lines.append(f"ATR(14): {_fmt(atr_val)} ({_fmt(atr_pct)}% of price) | {atr_trend}")
    else:
        lines.append("ATR(14): insufficient data")

    return "\n".join(lines)


def _key_levels_section(df: pd.DataFrame, current_price: float) -> str:
    """N-bar highs and lows with distance from current price."""
    lines = ["\n--- KEY PRICE LEVELS ---"]

    for period in (20, 50):
        n = min(period, len(df))
        window = df.tail(n)
        high = float(window["high"].max())
        low = float(window["low"].min())
        dist_high = ((current_price - high) / high) * 100
        dist_low = ((current_price - low) / low) * 100
        lines.append(
            f"{n}-bar High: {_fmt(high)} ({_fmt(dist_high, 2)}% away) | "
            f"{n}-bar Low: {_fmt(low)} ({_fmt(dist_low, 2)}% away)"
        )

    return "\n".join(lines)


def _price_structure_section(df: pd.DataFrame) -> str:
    """Higher-highs/higher-lows analysis."""
    lines = ["\n--- PRICE STRUCTURE ---"]
    lines.append(_detect_trend_structure(df))
    return "\n".join(lines)


def _volume_analysis_section(df: pd.DataFrame) -> str:
    """Current volume vs 20-bar average and volume trend."""
    lines = ["\n--- VOLUME ANALYSIS ---"]

    if "volume" not in df.columns:
        lines.append("Volume data not available.")
        return "\n".join(lines)

    vol_series = df["volume"]
    current_vol = _safe_last(vol_series)
    if current_vol is None:
        lines.append("Volume data not available.")
        return "\n".join(lines)

    avg_vol_series = calculate_sma(vol_series, 20)
    avg_vol = _safe_last(avg_vol_series)

    if avg_vol is not None and avg_vol > 0:
        relative_vol = (current_vol / avg_vol) * 100
        position = "above average" if relative_vol >= 100 else "below average"
        lines.append(
            f"Current Volume: {_fmt(current_vol, 0)} | "
            f"20-bar Avg Volume: {_fmt(avg_vol, 0)}"
        )
        lines.append(
            f"Relative Volume: {_fmt(relative_vol)}% of average | {position}"
        )
    else:
        lines.append(f"Current Volume: {_fmt(current_vol, 0)} | 20-bar Avg Volume: insufficient data")

    vol_10_ago = _safe_at(vol_series, -10)
    if vol_10_ago is not None and current_vol is not None:
        vol_trend = "rising" if current_vol > vol_10_ago else "falling"
    else:
        vol_trend = "N/A"
    lines.append(f"Volume Trend: {vol_trend} over last 10 bars")

    return "\n".join(lines)


def _rate_of_change_section(close: pd.Series) -> str:
    """Price ROC over 5 and 10 bars, and RSI acceleration."""
    lines = ["\n--- RATE OF CHANGE ---"]

    roc_5 = _pct_change(close, 5)
    roc_10 = _pct_change(close, 10)
    lines.append(f"Price ROC(5): {_fmt(roc_5) if roc_5 is not None else 'N/A'}%")
    lines.append(f"Price ROC(10): {_fmt(roc_10) if roc_10 is not None else 'N/A'}%")

    rsi = calculate_rsi(close, period=14)
    rsi_now = _safe_last(rsi)
    rsi_5_ago = _safe_at(rsi, -5)
    if rsi_now is not None and rsi_5_ago is not None:
        rsi_change = rsi_now - rsi_5_ago
        accel = "accelerating" if abs(rsi_change) > 2.0 else "decelerating"
        lines.append(f"RSI ROC(5): {_fmt(rsi_change)} ({accel})")
    else:
        lines.append("RSI ROC(5): insufficient data")

    return "\n".join(lines)


def _candle_analysis_section(df: pd.DataFrame) -> str:
    """Classify the last 3 candles and compute average body-to-range ratio."""
    lines = ["\n--- RECENT CANDLE ANALYSIS ---"]

    n = min(3, len(df))
    if n == 0:
        lines.append("No candle data available.")
        return "\n".join(lines)

    recent = df.tail(n)
    labels: list[str] = []
    ratios: list[float] = []

    for _, row in recent.iterrows():
        o, h, l, c = float(row["open"]), float(row["high"]), float(row["low"]), float(row["close"])
        body = abs(c - o)
        full_range = h - l

        if full_range > 0 and body < 0.1 * full_range:
            labels.append("doji")
        elif c > o:
            labels.append("bullish")
        elif c < o:
            labels.append("bearish")
        else:
            labels.append("doji")

        ratio = (body / full_range * 100) if full_range > 0 else 0.0
        ratios.append(ratio)

    lines.append(f"Last {n} candles: {' | '.join(labels)}")
    avg_ratio = sum(ratios) / len(ratios) if ratios else 0.0
    lines.append(f"Average body-to-range ratio ({n} bars): {_fmt(avg_ratio)}%")

    return "\n".join(lines)


def _news_section(articles: list[NewsArticle]) -> str:
    """Format news articles and aggregate sentiment for the LLM."""
    lines = ["\n--- RECENT NEWS & SENTIMENT ---"]
    now = datetime.now(tz=UTC)
    counts: dict[str, int] = {"positive": 0, "negative": 0, "neutral": 0}

    for i, article in enumerate(articles, 1):
        ago = _time_ago(article.published_utc, now)
        source_info = f"({article.source}, {ago})" if ago else f"({article.source})"
        lines.append(f'[{i}] "{article.title}" {source_info}')
        if article.url:
            lines.append(f"    URL: {article.url}")

        if article.sentiment:
            reasoning = f" — {article.sentiment_reasoning}" if article.sentiment_reasoning else ""
            lines.append(f"    Sentiment: {article.sentiment}{reasoning}")
            counts[article.sentiment] = counts.get(article.sentiment, 0) + 1

    parts = [f"{v} {k}" for k, v in counts.items() if v > 0]
    if parts:
        lines.append(f"News summary: {', '.join(parts)} out of {len(articles)} articles")

    return "\n".join(lines)


def _time_ago(published_utc: str, now: datetime) -> str:
    """Return a human-readable 'X ago' string, or empty on parse failure."""
    if not published_utc:
        return ""
    try:
        pub = datetime.fromisoformat(published_utc.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return ""

    delta = now - pub
    total_seconds = int(delta.total_seconds())
    if total_seconds < 0:
        return ""
    if total_seconds < 3600:
        minutes = max(1, total_seconds // 60)
        return f"{minutes}m ago"
    if total_seconds < 86400:
        hours = total_seconds // 3600
        return f"{hours}h ago"
    days = total_seconds // 86400
    return f"{days}d ago"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _detect_trend_structure(df: pd.DataFrame, lookback: int = 10) -> str:
    """Analyze recent swing highs/lows for structural trend."""
    n = min(lookback, len(df))
    if n < 4:
        return "Insufficient bars for structure analysis."

    window = df.tail(n)
    highs = window["high"].values
    lows = window["low"].values

    mid = n // 2
    first_half_high = float(highs[:mid].max())
    second_half_high = float(highs[mid:].max())
    first_half_low = float(lows[:mid].min())
    second_half_low = float(lows[mid:].min())

    higher_highs = second_half_high > first_half_high
    higher_lows = second_half_low > first_half_low

    if higher_highs and higher_lows:
        return f"Bullish structure: higher highs ({_fmt(first_half_high)} → {_fmt(second_half_high)}) and higher lows ({_fmt(first_half_low)} → {_fmt(second_half_low)})"
    if not higher_highs and not higher_lows:
        return f"Bearish structure: lower highs ({_fmt(first_half_high)} → {_fmt(second_half_high)}) and lower lows ({_fmt(first_half_low)} → {_fmt(second_half_low)})"
    if higher_highs and not higher_lows:
        return "Mixed structure: higher highs but lower lows (expanding range / indecision)"
    return "Mixed structure: lower highs but higher lows (contracting range / consolidation)"


def _pct_change(series: pd.Series, periods: int) -> float | None:
    """Return the percentage change of the series over *periods* bars."""
    if len(series) <= periods:
        return None
    current = series.iloc[-1]
    past = series.iloc[-1 - periods]
    if pd.isna(current) or pd.isna(past) or past == 0:
        return None
    return ((current - past) / past) * 100


def _fmt(value: float, decimals: int = 2) -> str:
    """Format a number for display, handling NaN gracefully."""
    if pd.isna(value):
        return "N/A"
    return f"{value:.{decimals}f}"


def _safe_last(series: pd.Series) -> float | None:
    """Return the last non-NaN value, or None."""
    if series.empty:
        return None
    val = series.iloc[-1]
    return None if pd.isna(val) else float(val)


def _safe_at(series: pd.Series, offset: int) -> float | None:
    """Return the value at *offset* from the end, or None."""
    idx = len(series) + offset
    if idx < 0 or idx >= len(series):
        return None
    val = series.iloc[idx]
    return None if pd.isna(val) else float(val)
