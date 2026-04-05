"""OpenAI function-calling schemas for the AI agent tool system.

Each entry in ``TOOL_SCHEMAS`` describes one tool that the LLM can invoke.
The executor sends this list to the LLM via the ``tools`` parameter.
"""

from __future__ import annotations

from typing import Any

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
    # Regime signals (continuous while condition is met, edge-masked for transitions)
    "ma_fast_above_slow",
    "ma_fast_below_slow",
    "ema_fast_above_slow",
    "ema_fast_below_slow",
    "macd_above_signal",
    "macd_below_signal",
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
    {
        "type": "function",
        "function": {
            "name": "run_quick_start_backtest",
            "description": (
                "Run a backtest using proven regime-based Quick Start rules for a single indicator type. "
                "Supported types: ma, ema, macd (regime, always-in-market), rsi, williams, boll, donchian, "
                "sr, atr, obv (threshold-based with TP/SL safety net). Use this to test a specific "
                "indicator with specific parameters."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string", "description": "Trading symbol, e.g. AAPL"},
                    "timeframe": {
                        "type": "string",
                        "enum": ["1m", "5m", "15m", "1h", "4h", "1d", "1w"],
                    },
                    "indicator_type": {
                        "type": "string",
                        "enum": ["ma", "ema", "macd", "rsi", "williams", "boll", "donchian", "sr", "atr", "obv"],
                        "description": "Indicator type for the strategy",
                    },
                    "params": {
                        "type": "object",
                        "description": (
                            "Optional indicator parameters to override defaults. "
                            'Example for ma: {"fast_period": 10, "slow_period": 100}'
                        ),
                    },
                    "asset_class": {
                        "type": "string",
                        "enum": ["forex", "stock", "crypto"],
                        "default": "stock",
                    },
                    "initial_capital": {"type": "number", "default": 10000.0},
                    "lookback_bars": {"type": "integer", "default": 500},
                },
                "required": ["symbol", "timeframe", "indicator_type"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_best_strategy",
            "description": (
                "Search across all indicator types and parameter combinations to find the best "
                "trading strategy. Tests ~120 strategies using proven entry/exit rule templates and "
                "returns the top 5 ranked by the chosen metric. This is the most efficient way to "
                "find profitable strategies — use it instead of guessing parameters one at a time."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string", "description": "Trading symbol, e.g. AAPL"},
                    "timeframe": {
                        "type": "string",
                        "enum": ["1m", "5m", "15m", "1h", "4h", "1d", "1w"],
                    },
                    "asset_class": {
                        "type": "string",
                        "enum": ["forex", "stock", "crypto"],
                        "default": "stock",
                    },
                    "initial_capital": {"type": "number", "default": 10000.0},
                    "lookback_bars": {"type": "integer", "default": 500},
                    "optimize_for": {
                        "type": "string",
                        "enum": ["sharpe_ratio", "total_return", "win_rate", "profit_factor"],
                        "default": "sharpe_ratio",
                        "description": "Metric to rank strategies by",
                    },
                    "indicator_types": {
                        "type": "array",
                        "items": {
                            "type": "string",
                            "enum": [
                                "ma",
                                "ema",
                                "macd",
                                "rsi",
                                "williams",
                                "boll",
                                "donchian",
                                "sr",
                                "atr",
                                "obv",
                            ],
                        },
                        "description": "Optional: limit search to specific indicator types. Omit to test all.",
                    },
                },
                "required": ["symbol", "timeframe"],
            },
        },
    },
]
