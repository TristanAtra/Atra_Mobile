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

from src.core.ai.context_builder import prepare_market_context
from src.core.backtest_service import run_legacy_backtest, run_multi_indicator_backtest
from src.core.dependencies import shared_data_provider, shared_news_provider
from src.models.schemas import BacktestRequest

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------


_VALID_TIMEFRAMES = frozenset({"1h", "4h", "1d", "1w"})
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
        result = run_multi_indicator_backtest(req_data)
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
            "available_indicator_types": ["ma", "rsi", "sr", "macd", "boll"],
            "available_conditions": {
                "ma": ["ma_cross_up", "ma_cross_down"],
                "ema": ["ema_cross_up", "ema_cross_down"],
                "rsi": ["rsi_oversold", "rsi_overbought"],
                "macd": ["macd_cross_up", "macd_cross_down"],
                "boll": ["boll_touch_lower", "boll_touch_upper"],
                "sr": ["sr_breakout_up", "sr_breakout_down"],
                "donchian": ["donchian_breakout_up", "donchian_breakout_down"],
                "williams": ["williams_oversold", "williams_overbought"],
                "obv": ["obv_rising", "obv_falling"],
                "atr": ["atr_rising", "atr_falling"],
            },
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
                            "long": {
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
                                                    "enum": [
                                                        "ma_cross_up",
                                                        "ma_cross_down",
                                                        "ema_cross_up",
                                                        "ema_cross_down",
                                                        "rsi_oversold",
                                                        "rsi_overbought",
                                                        "macd_cross_up",
                                                        "macd_cross_down",
                                                        "boll_touch_lower",
                                                        "boll_touch_upper",
                                                        "sr_breakout_up",
                                                        "sr_breakout_down",
                                                        "donchian_breakout_up",
                                                        "donchian_breakout_down",
                                                        "williams_oversold",
                                                        "williams_overbought",
                                                        "obv_rising",
                                                        "obv_falling",
                                                        "atr_rising",
                                                        "atr_falling",
                                                    ],
                                                    "description": "Signal condition. Use list_strategies to see valid conditions per indicator type.",
                                                },
                                            },
                                            "required": ["id", "indicatorId", "condition"],
                                        },
                                    },
                                    "logic": {"type": "string", "enum": ["AND", "OR"]},
                                },
                            },
                            "short": {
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
                                                    "enum": [
                                                        "ma_cross_up",
                                                        "ma_cross_down",
                                                        "ema_cross_up",
                                                        "ema_cross_down",
                                                        "rsi_oversold",
                                                        "rsi_overbought",
                                                        "macd_cross_up",
                                                        "macd_cross_down",
                                                        "boll_touch_lower",
                                                        "boll_touch_upper",
                                                        "sr_breakout_up",
                                                        "sr_breakout_down",
                                                        "donchian_breakout_up",
                                                        "donchian_breakout_down",
                                                        "williams_oversold",
                                                        "williams_overbought",
                                                        "obv_rising",
                                                        "obv_falling",
                                                        "atr_rising",
                                                        "atr_falling",
                                                    ],
                                                    "description": "Signal condition. Use list_strategies to see valid conditions per indicator type.",
                                                },
                                            },
                                            "required": ["id", "indicatorId", "condition"],
                                        },
                                    },
                                    "logic": {"type": "string", "enum": ["AND", "OR"]},
                                },
                            },
                        },
                    },
                    "exit_rules": {
                        "type": "object",
                        "properties": {
                            "tp": {"type": "number", "description": "Take profit percentage"},
                            "sl": {"type": "number", "description": "Stop loss percentage"},
                            "opposite_signal": {"type": "boolean", "default": False},
                            "max_holding_candles": {"type": "integer"},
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
