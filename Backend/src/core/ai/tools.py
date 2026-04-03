"""
AI agent tool definitions.

Each tool is a callable that the executor can invoke on behalf of the LLM.
Tools wrap existing business logic (backtest_service, context_builder, etc.)
and never contain business logic of their own.

The TOOL_REGISTRY maps tool names to (function, openai_schema) pairs so the
executor can both describe tools to the LLM and dispatch calls.
"""

from __future__ import annotations

import logging
from typing import Any

import pandas as pd
from pydantic import ValidationError

from src.core.ai.context_builder import prepare_market_context
from src.core.backtest_service import run_legacy_backtest, run_multi_indicator_backtest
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
from src.models.schemas import BacktestRequest, MultiIndicatorBacktestParams

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------


_VALID_TIMEFRAMES = VALID_TIMEFRAMES
_VALID_STRATEGIES = frozenset({"ma_cross", "breakout", "rsi", "macd"})
_VALID_ASSET_CLASSES = frozenset({"forex", "stock", "crypto"})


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

        results.append({
            "symbol": symbol,
            "price": current_price,
            "rsi": rsi_val,
            "trend": trend,
            "support": support,
            "resistance": resistance,
            "near_support": near_support,
            "near_resistance": near_resistance,
        })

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


def tool_run_backtest(
    symbol: str,
    timeframe: str,
    strategy: str,
    params: dict[str, Any] | None = None,
    initial_balance: float = 10000.0,
    asset_class: str = "stock",
) -> dict[str, Any]:
    """Run a legacy single-strategy backtest and return results."""
    try:
        symbol = _validate_symbol(symbol)
        timeframe = _validate_timeframe(timeframe)
    except ValueError as exc:
        return {"error": str(exc)}

    strategy = str(strategy).strip().lower()
    if strategy not in _VALID_STRATEGIES:
        return {"error": f"Invalid strategy {strategy!r}. Must be one of: {', '.join(sorted(_VALID_STRATEGIES))}"}

    asset_class = str(asset_class).strip().lower()
    if asset_class not in _VALID_ASSET_CLASSES:
        asset_class = "stock"

    initial_balance = max(100.0, min(float(initial_balance), 10_000_000.0))

    params = params or {}
    try:
        request = BacktestRequest(
            symbol=symbol,
            timeframe=timeframe,
            strategy=strategy,
            initial_balance=initial_balance,
            asset_class=asset_class,
            params=params,
        )
        result = run_legacy_backtest(request)
        return {
            "total_trades": result.total_trades,
            "win_rate": result.win_rate,
            "total_return": result.total_return,
            "max_drawdown": result.max_drawdown,
            "sharpe_ratio": result.sharpe_ratio,
            "profit_factor": result.profit_factor,
            "trade_count_by_status": _count_by_status(result.trades),
            "_trades": [t.model_dump() for t in result.trades],
        }
    except Exception as exc:
        logger.warning("tool_run_backtest failed: %s", exc)
        return {"error": str(exc)}


def tool_run_multi_indicator_backtest(
    symbol: str,
    timeframe: str,
    asset_class: str,
    initial_capital: float,
    indicators: list[dict[str, Any]],
    entry_rules: dict[str, Any],
    exit_rules: dict[str, Any] | None = None,
    lookback_bars: int = 500,
) -> dict[str, Any]:
    """Run a multi-indicator backtest with custom entry/exit rules."""
    try:
        symbol = _validate_symbol(symbol)
        timeframe = _validate_timeframe(timeframe)
    except ValueError as exc:
        return {"error": str(exc)}

    asset_class = str(asset_class).strip().lower()
    if asset_class not in _VALID_ASSET_CLASSES:
        asset_class = "stock"

    initial_capital = max(100.0, min(float(initial_capital), 10_000_000.0))

    # LLM sometimes nests exit_rules/lookback_bars inside entry_rules
    if exit_rules is None and isinstance(entry_rules, dict) and "exit_rules" in entry_rules:
        exit_rules = entry_rules.pop("exit_rules")
    if isinstance(entry_rules, dict) and "lookback_bars" in entry_rules:
        lookback_bars = int(entry_rules.pop("lookback_bars"))
    if exit_rules is None:
        exit_rules = {"tp": 2.0, "sl": 1.0, "opposite_signal": False}

    lookback_bars = max(100, min(int(lookback_bars), 50_000))

    if not indicators:
        return {"error": "At least one indicator is required."}

    indicators = _fill_default_params(indicators)

    try:
        req_data = {
            "symbol": symbol,
            "timeframe": timeframe,
            "asset_class": asset_class,
            "initial_capital": initial_capital,
            "indicators": indicators,
            "entry_rules": entry_rules,
            "exit_rules": exit_rules,
            "lookback_bars": lookback_bars,
        }
        validated = MultiIndicatorBacktestParams(**req_data)
        result = run_multi_indicator_backtest(validated.model_dump())
        return {
            "total_trades": result.total_trades,
            "win_rate": result.win_rate,
            "total_return": result.total_return,
            "max_drawdown": result.max_drawdown,
            "sharpe_ratio": result.sharpe_ratio,
            "profit_factor": result.profit_factor,
            "trade_count_by_status": _count_by_status(result.trades),
            "_trades": [t.model_dump() for t in result.trades],
        }
    except ValidationError as exc:
        logger.warning("tool_run_multi_indicator_backtest validation failed: %s", exc)
        return {"error": "Invalid multi-indicator backtest parameters."}
    except Exception as exc:
        logger.warning("tool_run_multi_indicator_backtest failed: %s", exc)
        return {"error": str(exc)}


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
# OpenAI function-calling schemas
# ---------------------------------------------------------------------------

# Valid signal conditions for multi-indicator tool schemas (aligned with multi_indicator engine).
_MI_SIGNAL_CONDITIONS: list[str] = [
    "ma_cross_up",
    "ma_cross_down",
    "ema_cross_up",
    "ema_cross_down",
    "atr_rising",
    "atr_falling",
    "rsi_oversold",
    "rsi_overbought",
    "sr_breakout_up",
    "sr_breakout_down",
    "sr_bounce_up",
    "sr_bounce_down",
    "macd_cross_up",
    "macd_cross_down",
    "boll_touch_lower",
    "boll_touch_upper",
    "donchian_breakout_up",
    "donchian_breakout_down",
    "donchian_touch_upper",
    "donchian_touch_lower",
    "williams_oversold",
    "williams_overbought",
    "obv_rising",
    "obv_falling",
]


def _trade_rule_object_schema() -> dict[str, Any]:
    """JSON-schema fragment for TradeRule (entry/exit indicator conditions)."""
    return {
        "type": "object",
        "properties": {
            "conditions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "indicatorId": {"type": "string"},
                        "condition": {
                            "type": "string",
                            "enum": _MI_SIGNAL_CONDITIONS,
                            "description": "Signal condition; must match indicator type.",
                        },
                    },
                    "required": ["id", "indicatorId", "condition"],
                },
            },
            "logic": {"type": "string", "enum": ["AND", "OR"]},
        },
    }


TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_market_context",
            "description": (
                "Fetch current market data and technical indicators for a symbol. "
                "Returns price action, trend, momentum, volatility, key levels, and price structure."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string", "description": "Trading symbol, e.g. AAPL, MSFT, EURUSD"},
                    "timeframe": {"type": "string", "enum": ["1h", "4h", "1d", "1w"], "description": "Chart timeframe"},
                },
                "required": ["symbol", "timeframe"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_backtest",
            "description": (
                "Run a single-strategy backtest. Use this for simple strategies like MA crossover, "
                "RSI, MACD, or breakout with standard parameters."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string", "description": "Trading symbol"},
                    "timeframe": {"type": "string", "enum": ["1h", "4h", "1d", "1w"]},
                    "strategy": {
                        "type": "string",
                        "enum": ["ma_cross", "breakout", "rsi", "macd"],
                        "description": "Strategy type",
                    },
                    "params": {
                        "type": "object",
                        "description": "Strategy-specific parameters (e.g. fast_period, slow_period, tp, sl)",
                    },
                    "initial_balance": {"type": "number", "default": 10000.0, "description": "Starting capital in USD"},
                    "asset_class": {
                        "type": "string",
                        "enum": ["forex", "stock", "crypto"],
                        "default": "stock",
                    },
                },
                "required": ["symbol", "timeframe", "strategy"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_multi_indicator_backtest",
            "description": (
                "Run an advanced multi-indicator backtest with custom entry/exit rules. "
                "Combine indicators with AND/OR logic. Use list_strategies first to see available conditions."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string"},
                    "timeframe": {"type": "string", "enum": ["1h", "4h", "1d", "1w"]},
                    "asset_class": {"type": "string", "enum": ["forex", "stock", "crypto"]},
                    "initial_capital": {"type": "number", "default": 10000.0},
                    "indicators": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string"},
                                "type": {
                                    "type": "string",
                                    "enum": [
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
                                },
                                "label": {"type": "string"},
                                "params": {"type": "object"},
                            },
                            "required": ["id", "type", "label"],
                        },
                    },
                    "entry_rules": {
                        "type": "object",
                        "properties": {
                            "long": _trade_rule_object_schema(),
                            "short": _trade_rule_object_schema(),
                        },
                    },
                    "exit_rules": {
                        "type": "object",
                        "properties": {
                            "tp": {"type": "number", "description": "Take profit percentage"},
                            "sl": {"type": "number", "description": "Stop loss percentage"},
                            "opposite_signal": {
                                "type": "boolean",
                                "default": False,
                                "description": (
                                    "Exit on indicator signal; requires signal_exit and/or "
                                    "signal_exit_long / signal_exit_short with conditions."
                                ),
                            },
                            "max_holding_candles": {"type": "integer"},
                            "signal_exit": {
                                **_trade_rule_object_schema(),
                                "description": (
                                    "Optional: same indicator exit rule for both long and short trades "
                                    "(used when opposite_signal is true, alone or with per-side rules)."
                                ),
                            },
                            "signal_exit_long": {
                                **_trade_rule_object_schema(),
                                "description": "Optional: exit LONG positions when this rule matches.",
                            },
                            "signal_exit_short": {
                                **_trade_rule_object_schema(),
                                "description": "Optional: exit SHORT positions when this rule matches.",
                            },
                        },
                    },
                    "lookback_bars": {"type": "integer", "default": 500, "description": "Number of bars to backtest"},
                },
                "required": ["symbol", "timeframe", "asset_class", "initial_capital", "indicators", "entry_rules"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_strategies",
            "description": "List all available trading strategies with their parameters and valid conditions.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_results",
            "description": "Compare two backtest results side by side to determine which strategy performed better.",
            "parameters": {
                "type": "object",
                "properties": {
                    "result_a": {"type": "object", "description": "First backtest result metrics"},
                    "result_b": {"type": "object", "description": "Second backtest result metrics"},
                    "label_a": {"type": "string", "default": "Strategy A"},
                    "label_b": {"type": "string", "default": "Strategy B"},
                },
                "required": ["result_a", "result_b"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_news",
            "description": (
                "Fetch recent financial news articles and sentiment for a symbol. "
                "Returns headlines, sources, publication times, and per-ticker sentiment "
                "from Polygon.io News API."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string", "description": "Trading symbol, e.g. AAPL, MSFT, EURUSD"},
                    "limit": {
                        "type": "integer",
                        "default": 5,
                        "description": "Max articles to return (1-20)",
                    },
                },
                "required": ["symbol"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "scan_symbols",
            "description": (
                "Scan multiple symbols and return a summary table with price, RSI, trend direction "
                "(vs SMA50), and proximity to support/resistance. Use this when the user wants to "
                "compare or screen multiple stocks. Max 10 symbols per call."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "symbols": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of trading symbols to scan (max 10). Example: ['AAPL', 'MSFT', 'GOOGL']",
                    },
                    "timeframe": {
                        "type": "string",
                        "enum": ["1m", "5m", "15m", "1h", "4h", "1d", "1w"],
                        "description": "Chart timeframe for the scan",
                    },
                },
                "required": ["symbols", "timeframe"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "score_setup",
            "description": (
                "Score a trading setup using technical indicators. Returns trend (1-5), momentum (1-5), "
                "volatility (1-5), and overall (1-10) scores with detailed indicator values. "
                "Use this to evaluate the quality of a setup before entering a trade."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {
                        "type": "string",
                        "description": "Trading symbol, e.g. AAPL, MSFT, EURUSD",
                    },
                    "timeframe": {
                        "type": "string",
                        "enum": ["1m", "5m", "15m", "1h", "4h", "1d", "1w"],
                        "description": "Chart timeframe for analysis",
                    },
                },
                "required": ["symbol", "timeframe"],
            },
        },
    },
]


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
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


_DEFAULT_INDICATOR_PARAMS: dict[str, dict[str, Any]] = {
    "ma": {"fast_period": 20, "slow_period": 50},
    "ema": {"fast_period": 12, "slow_period": 26},
    "rsi": {"rsi_period": 14, "overbought": 70, "oversold": 30},
    "macd": {"fast_ema": 12, "slow_ema": 26, "signal_period": 9},
    "boll": {"period": 20, "std_dev": 2.0},
    "sr": {"sensitivity": 0.5},
    "atr": {"atr_period": 14},
    "donchian": {"period": 20},
    "williams": {"period": 14, "overbought": -20, "oversold": -80},
    "obv": {},
}


def _fill_default_params(indicators: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ensure each indicator has a params dict, filling defaults for missing ones."""
    for ind in indicators:
        if "params" not in ind or not ind["params"]:
            ind["params"] = dict(_DEFAULT_INDICATOR_PARAMS.get(ind.get("type", ""), {}))
    return indicators


def _count_by_status(trades: list[Any]) -> dict[str, int]:
    """Count trades by status (WIN/LOSS/BREAKEVEN)."""
    counts: dict[str, int] = {}
    for t in trades:
        status = t.status if hasattr(t, "status") else t.get("status", "UNKNOWN")
        counts[status] = counts.get(status, 0) + 1
    return counts


def _determine_better(
    metric: str,
    val_a: Any,
    val_b: Any,
    label_a: str,
    label_b: str,
) -> str:
    """Determine which result is better for a given metric."""
    if not isinstance(val_a, (int, float)) or not isinstance(val_b, (int, float)):
        return "N/A"

    higher_is_better = metric in ("win_rate", "total_return", "sharpe_ratio", "profit_factor", "total_trades")

    if val_a == val_b:
        return "tie"
    if higher_is_better:
        return label_a if val_a > val_b else label_b
    return label_a if val_a < val_b else label_b
