"""
src/models/schemas.py
Pydantic request/response models for the API.
"""

from typing import Any, Literal

from pydantic import BaseModel, Field

# --- BACKTEST MODELS ---


class BacktestRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=30)
    timeframe: str = Field(..., min_length=1, max_length=10)
    strategy: str = "breakout"

    # Money Management
    initial_balance: float = Field(10000.0, ge=0)
    asset_class: Literal["forex", "stock", "crypto"] = "forex"

    # Params
    params: dict[str, Any] = {}

    class Config:
        extra = "ignore"


# --- MULTI-INDICATOR MODELS ---


class IndicatorConfig(BaseModel):
    """Aligned with Strategy Lab indicator types."""

    id: str
    type: Literal["ma", "ema", "rsi", "sr", "macd", "boll", "atr", "donchian", "williams", "obv"]
    label: str
    params: dict[str, Any]


class RuleCondition(BaseModel):
    id: str
    indicatorId: str
    condition: str  # ma_cross_up, rsi_oversold, etc.


class TradeRule(BaseModel):
    conditions: list[RuleCondition]
    logic: Literal["AND", "OR"]


class EntryRules(BaseModel):
    long: TradeRule
    short: TradeRule


class ExitRules(BaseModel):
    """
    Exit rules for multi-indicator backtests.

    Indicator-based exits use the same TradeRule shape as entry_rules (conditions + logic).

    Precedence when opposite_signal is True (see run_multi_indicator_backtest):
    - If signal_exit_long / signal_exit_short (or signal_exit for both) are provided,
      those rules drive indicator exits; auto-flip-from-entry is not applied.
    - If they are omitted, entry rules are flipped to opposites (legacy behavior).
    """

    tp: float | None = None
    sl: float | None = None
    opposite_signal: bool | None = False
    signal_exit: TradeRule | None = None
    signal_exit_long: TradeRule | None = None
    signal_exit_short: TradeRule | None = None
    max_holding_candles: int | None = None


class MultiIndicatorBacktestParams(BaseModel):
    symbol: str
    timeframe: str
    asset_class: Literal["forex", "stock", "crypto"]
    initial_capital: float = Field(..., ge=0, description="Starting capital; must be >= 0")
    indicators: list[IndicatorConfig]
    entry_rules: EntryRules
    exit_rules: ExitRules
    lookback_bars: int | None = Field(None, ge=0, description="Limit backtest to last N bars; must be >= 0 if provided")


class Trade(BaseModel):
    id: str
    entry_time: int
    exit_time: int
    entry_price: float
    exit_price: float
    type: str
    size: float
    pnl: float
    pnl_percent: float
    status: str


class BacktestResult(BaseModel):
    total_trades: int
    win_rate: float
    total_return: float
    max_drawdown: float
    sharpe_ratio: float
    profit_factor: float
    trades: list[Trade]
    equity_curve: list[dict[str, float]]


# --- INDICATOR BATCH MODELS ---


class BatchIndicatorItem(BaseModel):
    key: str | None = None
    type: str
    params: dict[str, Any] = {}


class BatchIndicatorRequest(BaseModel):
    symbol: str
    timeframe: str
    indicators: list[BatchIndicatorItem] = Field(..., max_length=10)
    from_ts: int | None = Field(None, alias="from")
    to_ts: int | None = Field(None, alias="to")
    warmup: bool | None = None

    class Config:
        populate_by_name = True
