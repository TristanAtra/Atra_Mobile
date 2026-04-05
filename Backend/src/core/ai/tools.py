"""
AI agent tool definitions.

Each tool is a callable that the executor can invoke on behalf of the LLM.
Tools wrap existing business logic (backtest_service, context_builder, etc.)
and never contain business logic of their own.

Sub-modules:
    tool_schemas  — OpenAI function-calling JSON schemas (``TOOL_SCHEMAS``)
    tools_backtest — Backtesting tools, strategy templates, parameter grids
"""

from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from src.core.ai.context_builder import prepare_market_context

# Re-export schemas so ``from src.core.ai.tools import TOOL_SCHEMAS`` still works.
from src.core.ai.tool_schemas import TOOL_SCHEMAS  # noqa: F401

# Re-export backtest tools so existing consumers keep working.
from src.core.ai.tools_backtest import (  # noqa: F401
    _DEFAULT_INDICATOR_PARAMS,
    _STRATEGY_TEMPLATES,
    _SWEEP_GRIDS,
    _count_by_status,
    _determine_better,
    _fill_default_params,
    tool_find_best_strategy,
    tool_run_backtest,
    tool_run_multi_indicator_backtest,
    tool_run_quick_start_backtest,
)
from src.core.dependencies import shared_data_provider, shared_news_provider
from src.core.indicators import (
    calculate_atr,
    calculate_bollinger,
    calculate_ema,
    calculate_macd,
    calculate_rsi,
    calculate_sma,
)
from src.core.validation import VALID_TIMEFRAMES

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Shared validation helpers (also imported by tools_backtest)
# ---------------------------------------------------------------------------

_VALID_TIMEFRAMES = VALID_TIMEFRAMES


def _validate_symbol(symbol: str) -> str:
    """Validate and normalize a trading symbol."""
    symbol = str(symbol).strip().upper()
    if not symbol or len(symbol) > 20:
        raise ValueError(f"Invalid symbol: {symbol!r}")
    return symbol


def _validate_timeframe(timeframe: str) -> str:
    """Validate timeframe is one of the supported values."""
    timeframe = str(timeframe).strip().lower()
    if timeframe not in _VALID_TIMEFRAMES:
        raise ValueError(f"Invalid timeframe {timeframe!r}. Must be one of: {', '.join(sorted(_VALID_TIMEFRAMES))}")
    return timeframe


def _last_valid(series: pd.Series) -> float | None:
    """Return the last non-NaN value in a pandas Series, or None."""
    valid = series.dropna()
    if valid.empty:
        return None
    return float(valid.iloc[-1])


# ---------------------------------------------------------------------------
# Market / analysis tool implementations
# ---------------------------------------------------------------------------


def tool_get_market_context(symbol: str, timeframe: str) -> dict[str, Any]:
    """Fetch OHLCV data and return structured market context for analysis."""
    try:
        symbol = _validate_symbol(symbol)
        timeframe = _validate_timeframe(timeframe)
    except ValueError as exc:
        return {"error": str(exc)}

    df = shared_data_provider.get_data_stale_first(symbol, timeframe)
    if df is None or df.empty:
        return {"error": f"No market data available for {symbol} ({timeframe})."}

    news_articles = shared_news_provider.fetch_news(symbol)
    context = prepare_market_context(df, symbol, timeframe, news_articles=news_articles)
    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "bars_available": len(df),
        "news_articles": len(news_articles),
        "context": context,
    }


def tool_scan_symbols(symbols: list[str], timeframe: str) -> dict[str, Any]:
    """Scan multiple symbols and return a summary with price, RSI, trend, and S/R proximity."""
    try:
        timeframe = _validate_timeframe(timeframe)
    except ValueError as exc:
        return {"error": str(exc)}

    symbols = symbols[:10]
    results: list[dict[str, Any]] = []

    for raw_symbol in symbols:
        try:
            symbol = _validate_symbol(raw_symbol)
        except ValueError:
            continue

        df = shared_data_provider.get_data_stale_first(symbol, timeframe)
        if df is None or df.empty:
            results.append({"symbol": symbol, "error": "no data"})
            continue

        close = df["close"]
        current_price = float(close.iloc[-1])

        # RSI
        rsi_series = calculate_rsi(close, 14)
        rsi_val = _last_valid(rsi_series)

        # SMA50 and trend
        sma50_series = calculate_sma(close, 50)
        sma50_val = _last_valid(sma50_series)
        if sma50_val is None:
            trend = "insufficient_data"
        elif current_price > sma50_val:
            trend = "above_sma50"
        else:
            trend = "below_sma50"

        # Support/Resistance from 20-bar window
        window = df.tail(20)
        resistance = float(window["high"].max())
        support = float(window["low"].min())
        near_support = abs((current_price - support) / support * 100) < 2.0
        near_resistance = abs((resistance - current_price) / current_price * 100) < 2.0

        results.append(
            {
                "symbol": symbol,
                "price": current_price,
                "rsi": rsi_val,
                "trend": trend,
                "support": support,
                "resistance": resistance,
                "near_support": near_support,
                "near_resistance": near_resistance,
            }
        )

    return {"scanned": len(results), "symbols": results}


def tool_score_setup(symbol: str, timeframe: str) -> dict[str, Any]:
    """Score a trading setup using deterministic technical indicators."""
    try:
        symbol = _validate_symbol(symbol)
        timeframe = _validate_timeframe(timeframe)
    except ValueError as exc:
        return {"error": str(exc)}

    df = shared_data_provider.get_data_stale_first(symbol, timeframe)
    if df is None or df.empty:
        return {"error": f"No market data available for {symbol} ({timeframe})."}
    if len(df) < 50:
        return {"error": f"Insufficient data (need at least 50 bars, got {len(df)}) for {symbol} ({timeframe})."}

    close = df["close"]
    current_price = float(close.iloc[-1])

    # Compute indicators
    sma20 = calculate_sma(close, 20)
    sma50 = calculate_sma(close, 50)
    ema21 = calculate_ema(close, 21)
    rsi = calculate_rsi(close, 14)
    macd_line, signal_line, histogram = calculate_macd(close)
    upper, _, lower = calculate_bollinger(close)
    atr = calculate_atr(df)

    # Get last values (default to 0.0 if all NaN)
    sma20_val = _last_valid(sma20) or 0.0
    sma50_val = _last_valid(sma50) or 0.0
    ema21_val = _last_valid(ema21) or 0.0
    rsi_val = _last_valid(rsi) or 50.0
    macd_val = _last_valid(macd_line) or 0.0
    signal_val = _last_valid(signal_line) or 0.0
    hist_val = _last_valid(histogram) or 0.0
    upper_val = _last_valid(upper) or 0.0
    lower_val = _last_valid(lower) or 0.0
    atr_val = _last_valid(atr) or 0.0

    # Values N bars ago for comparisons
    hist_3ago = float(histogram.iloc[-4]) if len(histogram) >= 4 and not pd.isna(histogram.iloc[-4]) else 0.0
    sma20_10ago = float(sma20.iloc[-11]) if len(sma20) >= 11 and not pd.isna(sma20.iloc[-11]) else None
    upper_10ago = float(upper.iloc[-11]) if len(upper) >= 11 and not pd.isna(upper.iloc[-11]) else None
    lower_10ago = float(lower.iloc[-11]) if len(lower) >= 11 and not pd.isna(lower.iloc[-11]) else None
    band_width = upper_val - lower_val
    band_width_10ago = (upper_10ago - lower_10ago) if upper_10ago is not None and lower_10ago is not None else None
    atr_10ago = float(atr.iloc[-11]) if len(atr) >= 11 and not pd.isna(atr.iloc[-11]) else None

    # --- Trend score (1-5) ---
    trend_raw = 0
    if current_price > sma20_val:
        trend_raw += 1
    if current_price > sma50_val:
        trend_raw += 1
    if current_price > ema21_val:
        trend_raw += 1
    if sma20_val > sma50_val:
        trend_raw += 1
    if sma20_10ago is not None and sma20_val > sma20_10ago:
        trend_raw += 1
    trend_score = max(1, min(5, trend_raw))

    # --- Momentum score (1-5) ---
    momentum_raw = 0
    if 50 <= rsi_val <= 70:
        momentum_raw += 2
    elif 30 <= rsi_val < 50:
        momentum_raw += 1
    if macd_val > signal_val:
        momentum_raw += 1
    if hist_val > 0:
        momentum_raw += 1
    if abs(hist_val) > abs(hist_3ago):
        momentum_raw += 1
    momentum_score = max(1, min(5, momentum_raw))

    # --- Volatility score (1-5) ---
    volatility_raw = 0
    boll_position_pct = ((current_price - lower_val) / band_width * 100) if band_width > 0 else 50.0
    if 20 <= boll_position_pct <= 80:
        volatility_raw += 2
    elif 0 <= boll_position_pct <= 100:
        volatility_raw += 1
    atr_pct = (atr_val / current_price * 100) if current_price > 0 else 0.0
    if atr_pct < 5:
        volatility_raw += 1
    if band_width_10ago is not None and band_width < band_width_10ago:
        volatility_raw += 1
    if atr_10ago is not None:
        if atr_val <= atr_10ago * 1.5:
            volatility_raw += 1
    else:
        volatility_raw += 1
    volatility_score = max(1, min(5, volatility_raw))

    # --- Overall score (1-10) ---
    overall_raw = round((trend_score * 0.4 + momentum_score * 0.35 + volatility_score * 0.25) * 2)
    overall_score = max(1, min(10, overall_raw))

    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "trend_score": trend_score,
        "momentum_score": momentum_score,
        "volatility_score": volatility_score,
        "overall_score": overall_score,
        "details": {
            "price": current_price,
            "sma20": sma20_val,
            "sma50": sma50_val,
            "ema21": ema21_val,
            "rsi": rsi_val,
            "macd": macd_val,
            "macd_signal": signal_val,
            "macd_histogram": hist_val,
            "bollinger_position_pct": round(boll_position_pct, 2),
            "atr": atr_val,
            "atr_pct": round(atr_pct, 2),
        },
    }


def tool_get_news(symbol: str, limit: int = 5) -> dict[str, Any]:
    """Fetch recent financial news articles for a symbol."""
    try:
        symbol = _validate_symbol(symbol)
    except ValueError as exc:
        return {"error": str(exc)}

    limit = max(1, min(int(limit), 20))
    articles = shared_news_provider.fetch_news(symbol, limit=limit)

    if not articles:
        return {"symbol": symbol, "article_count": 0, "articles": [], "sentiment_summary": {}}

    formatted = []
    counts: dict[str, int] = {}
    for article in articles:
        entry: dict[str, Any] = {
            "title": article.title,
            "source": article.source,
            "published_utc": article.published_utc,
            "url": article.url,
        }
        if article.sentiment:
            entry["sentiment"] = article.sentiment
            entry["sentiment_reasoning"] = article.sentiment_reasoning or ""
            counts[article.sentiment] = counts.get(article.sentiment, 0) + 1
        formatted.append(entry)

    return {
        "symbol": symbol,
        "article_count": len(formatted),
        "articles": formatted,
        "sentiment_summary": counts,
    }


def tool_list_strategies() -> dict[str, Any]:
    """Return available strategies and their parameter schemas."""
    return {
        "legacy_strategies": [
            {
                "name": "ma_cross",
                "description": "Moving Average Crossover. Goes long on golden cross, short on death cross.",
                "parameters": {
                    "fast_period": {"type": "int", "default": 20, "description": "Fast MA period"},
                    "slow_period": {"type": "int", "default": 50, "description": "Slow MA period"},
                    "tp": {"type": "float", "default": 2.0, "description": "Take profit %"},
                    "sl": {"type": "float", "default": 1.0, "description": "Stop loss %"},
                    "exit_opposite_cross": {
                        "type": "bool",
                        "default": False,
                        "description": "Exit on opposite MA cross",
                    },
                    "max_holding_candles": {"type": "int", "default": 200, "description": "Max bars to hold a trade"},
                },
            },
            {
                "name": "breakout",
                "description": "Support/Resistance Breakout. Enters on price breaking key levels.",
                "parameters": {
                    "sensitivity": {
                        "type": "float",
                        "default": 0.5,
                        "range": "0.1-1.0",
                        "description": "S/R detection sensitivity",
                    },
                    "lookback": {"type": "int", "default": 100, "description": "Lookback bars for S/R detection"},
                    "trigger_pct": {"type": "float", "default": 0.1, "description": "Entry trigger % past level"},
                    "style": {
                        "type": "str",
                        "default": "breakout",
                        "options": ["breakout", "reversal"],
                        "description": "Entry style",
                    },
                    "tp": {"type": "float", "default": 2.0, "description": "Take profit %"},
                    "sl": {"type": "float", "default": 1.0, "description": "Stop loss %"},
                },
            },
            {
                "name": "rsi",
                "description": "RSI Mean Reversion. Buys oversold, sells overbought.",
                "parameters": {
                    "period": {"type": "int", "default": 14, "description": "RSI period"},
                    "lower": {"type": "int", "default": 30, "description": "Oversold threshold"},
                    "upper": {"type": "int", "default": 70, "description": "Overbought threshold"},
                    "tp": {"type": "float", "default": 2.0, "description": "Take profit %"},
                    "sl": {"type": "float", "default": 1.0, "description": "Stop loss %"},
                },
            },
            {
                "name": "macd",
                "description": "MACD Signal Crossover. Enters on MACD/signal line crosses.",
                "parameters": {
                    "fast": {"type": "int", "default": 12, "description": "MACD fast period"},
                    "slow": {"type": "int", "default": 26, "description": "MACD slow period"},
                    "signal": {"type": "int", "default": 9, "description": "Signal line period"},
                    "tp": {"type": "float", "default": 2.0, "description": "Take profit %"},
                    "sl": {"type": "float", "default": 1.0, "description": "Stop loss %"},
                },
            },
        ],
        "multi_indicator": {
            "description": "Combine multiple indicators with AND/OR logic for entry/exit.",
            "available_indicator_types": [
                "ma",
                "ema",
                "rsi",
                "sr",
                "macd",
                "boll",
                "atr",
                "donchian",
                "williams",
                "obv",
            ],
            "available_conditions": {
                "ma": ["ma_cross_up", "ma_cross_down"],
                "ema": ["ema_cross_up", "ema_cross_down"],
                "rsi": ["rsi_oversold", "rsi_overbought"],
                "macd": ["macd_cross_up", "macd_cross_down"],
                "boll": ["boll_touch_lower", "boll_touch_upper"],
                "sr": ["sr_breakout_up", "sr_breakout_down", "sr_bounce_up", "sr_bounce_down"],
                "donchian": [
                    "donchian_breakout_up",
                    "donchian_breakout_down",
                    "donchian_touch_upper",
                    "donchian_touch_lower",
                ],
                "williams": ["williams_oversold", "williams_overbought"],
                "obv": ["obv_rising", "obv_falling"],
                "atr": ["atr_rising", "atr_falling"],
            },
            "exit_signal_note": (
                "When opposite_signal is true, set signal_exit and/or signal_exit_long / "
                "signal_exit_short with at least one condition each (no automatic exits from entry rules)."
            ),
        },
    }


def tool_compare_results(
    result_a: dict[str, Any],
    result_b: dict[str, Any],
    label_a: str = "Strategy A",
    label_b: str = "Strategy B",
) -> dict[str, Any]:
    """Compare two backtest results side by side."""
    metrics = ["total_trades", "win_rate", "total_return", "max_drawdown", "sharpe_ratio", "profit_factor"]

    comparison: dict[str, Any] = {}
    for m in metrics:
        val_a = result_a.get(m, "N/A")
        val_b = result_b.get(m, "N/A")
        better = _determine_better(m, val_a, val_b, label_a, label_b)
        comparison[m] = {"label_a": val_a, "label_b": val_b, "better": better}

    return {
        "label_a": label_a,
        "label_b": label_b,
        "metrics": comparison,
    }


# ---------------------------------------------------------------------------
# Tool registry: name -> callable
# ---------------------------------------------------------------------------

TOOL_FUNCTIONS: dict[str, Any] = {
    "get_market_context": tool_get_market_context,
    "run_backtest": tool_run_backtest,
    "run_multi_indicator_backtest": tool_run_multi_indicator_backtest,
    "list_strategies": tool_list_strategies,
    "compare_results": tool_compare_results,
    "get_news": tool_get_news,
    "scan_symbols": tool_scan_symbols,
    "score_setup": tool_score_setup,
    "run_quick_start_backtest": tool_run_quick_start_backtest,
    "find_best_strategy": tool_find_best_strategy,
}
