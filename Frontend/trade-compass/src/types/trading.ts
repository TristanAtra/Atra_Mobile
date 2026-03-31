// Chart display types
export type ChartType = "candlestick" | "bar" | "line";

// Market Data Types
export interface Candle {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume?: number;
}

export interface IndicatorRange {
  from?: number;
  to?: number;
}

export interface SwingLevel {
  price: number;
  type: "support" | "resistance";
  start_ts: number; // Start timestamp in seconds
  end_ts: number; // End timestamp in seconds
}

// Backtest Types
export type StrategyType = "ma_cross" | "breakout" | "rsi";
export type TradingStyle = "breakout" | "reversal";

// Money Management Types
export type AssetClass = "forex" | "stock" | "crypto";
export type OrderType = "fixed_units" | "percent_equity";

// Backend API request format
export interface BacktestParams {
  strategy: StrategyType;
  symbol: string;
  timeframe: string;
  sensitivity: number; // S/R Sensitivity from slider
  // Money Management
  asset_class: AssetClass;
  initial_capital: number;
  // Strategy-specific params
  params: {
    // Common
    tp: number; // Take Profit %
    sl: number; // Stop Loss %
    // MA Cross
    fast_period?: number;
    slow_period?: number;
    // MA Cross Exit Conditions
    exit_tp_sl?: boolean; // Enable TP/SL exit (default: true)
    exit_opposite_cross?: boolean; // Enable opposite crossover exit (default: false)
    exit_time_limit?: boolean; // Enable time/candle limit exit (default: true)
    max_holding_candles?: number; // Max candles to hold (default: 200)
    // RSI
    rsi_period?: number;
    overbought?: number; // RSI overbought (and also reused by Williams %R config below)
    oversold?: number; // RSI oversold (and also reused by Williams %R config below)
    // Breakout
    style?: TradingStyle; // 'breakout' (trend following) or 'reversal' (mean reversion)
    history_bars?: number;
    trigger_pct?: number; // Can be negative for front-running entries
  };
}

// Indicator sync configuration (for syncing chart with Strategy Lab on backtest)
export interface IndicatorSyncConfig {
  strategy: StrategyType;
  // MA Cross
  fastPeriod?: number;
  slowPeriod?: number;
  // RSI
  rsiPeriod?: number;
  // Breakout/S&R
  sensitivity?: number;
  showSRLines?: boolean;
}

// Full indicator sync from Strategy Lab (replaces chart indicators entirely)
export interface ChartIndicatorSync {
  indicators: IndicatorConfig[];
  clearExisting: boolean;
}

// Custom indicator parameters for chart rendering
export interface RsiChartParams {
  period: number;
  overbought: number;
  oversold: number;
}

export interface MacdChartParams {
  fast: number;
  slow: number;
  signal: number;
}

export interface EmaChartParams {
  fast: number;
  slow: number;
}

export interface SmaChartParams {
  fast: number;
  slow: number;
}

export interface BollingerChartParams {
  period: number;
  std: number;
}

export interface DonchianChartParams {
  period: number;
}

export interface WilliamsChartParams {
  period: number;
  oversold: number;
  overbought: number;
}

// OBV doesn't require parameters (it's cumulative)
export interface ObvChartParams {
  // No parameters needed for OBV
}

// ============= MULTI-INDICATOR BACKTESTING TYPES =============

// Available indicator types for multi-indicator strategy
export type MultiIndicatorType =
  | "ma"
  | "ema"
  | "atr"
  | "rsi"
  | "sr"
  | "macd"
  | "boll"
  | "donchian"
  | "williams"
  | "obv";

// Individual indicator configuration
export interface IndicatorConfig {
  id: string;
  type: MultiIndicatorType;
  label: string; // Display label
  params: {
    // MA
    fast_period?: number;
    slow_period?: number;
    // ATR
    atr_period?: number;
    // RSI
    rsi_period?: number;
    overbought?: number;
    oversold?: number;
    // S/R
    sensitivity?: number;
    style?: TradingStyle;
    // MACD
    fast_ema?: number;
    slow_ema?: number;
    signal_period?: number;
    // Bollinger
    bb_period?: number;
    bb_std?: number;
    // Donchian
    dc_period?: number;
    // Williams %R
    wr_period?: number;
  };
}

// Signal conditions for entry/exit rules
export type SignalCondition =
  | "ma_cross_up" // Fast MA crosses above Slow MA
  | "ma_cross_down" // Fast MA crosses below Slow MA
  | "ma_fast_above_slow" // Fast MA above slow MA (regime)
  | "ma_fast_below_slow" // Fast MA at or below slow MA (regime)
  | "ema_cross_up" // Fast EMA crosses above Slow EMA
  | "ema_cross_down" // Fast EMA crosses below Slow EMA
  | "ema_fast_above_slow" // Fast EMA above slow EMA (regime)
  | "ema_fast_below_slow" // Fast EMA at or below slow EMA (regime)
  | "atr_rising" // ATR rising
  | "atr_falling" // ATR falling
  | "rsi_oversold" // RSI crosses above oversold level
  | "rsi_overbought" // RSI crosses below overbought level
  | "sr_breakout_up" // Price breaks above resistance
  | "sr_breakout_down" // Price breaks below support
  | "sr_bounce_up" // Price bounces from support
  | "sr_bounce_down" // Price bounces from resistance
  | "macd_cross_up" // MACD crosses above signal
  | "macd_cross_down" // MACD crosses below signal
  | "macd_above_signal" // MACD line above signal (regime)
  | "macd_below_signal" // MACD line at or below signal (regime)
  | "boll_touch_lower" // Price touches lower band
  | "boll_touch_upper" // Price touches upper band
  | "donchian_breakout_up" // Price breaks above upper band
  | "donchian_breakout_down" // Price breaks below lower band
  | "donchian_touch_upper" // Price touches upper band
  | "donchian_touch_lower" // Price touches lower band
  | "williams_oversold" // Williams %R crosses above oversold level
  | "williams_overbought" // Williams %R crosses below overbought level
  | "obv_rising" // OBV is rising
  | "obv_falling" // OBV is falling
  | "tp_hit" // Take profit hit
  | "sl_hit" // Stop loss hit
  | "time_limit"; // Max holding period reached

export type LogicOperator = "AND" | "OR";

// Maps each signal condition to its opposite (used for "Exit on Opposite Signal")
export const OPPOSITE_CONDITION: Partial<Record<SignalCondition, SignalCondition>> = {
  ma_cross_up: "ma_cross_down",
  ma_cross_down: "ma_cross_up",
  ma_fast_above_slow: "ma_fast_below_slow",
  ma_fast_below_slow: "ma_fast_above_slow",
  ema_cross_up: "ema_cross_down",
  ema_cross_down: "ema_cross_up",
  ema_fast_above_slow: "ema_fast_below_slow",
  ema_fast_below_slow: "ema_fast_above_slow",
  atr_rising: "atr_falling",
  atr_falling: "atr_rising",
  rsi_oversold: "rsi_overbought",
  rsi_overbought: "rsi_oversold",
  macd_cross_up: "macd_cross_down",
  macd_cross_down: "macd_cross_up",
  macd_above_signal: "macd_below_signal",
  macd_below_signal: "macd_above_signal",
  boll_touch_lower: "boll_touch_upper",
  boll_touch_upper: "boll_touch_lower",
  donchian_breakout_up: "donchian_breakout_down",
  donchian_breakout_down: "donchian_breakout_up",
  donchian_touch_upper: "donchian_touch_lower",
  donchian_touch_lower: "donchian_touch_upper",
  williams_oversold: "williams_overbought",
  williams_overbought: "williams_oversold",
  obv_rising: "obv_falling",
  obv_falling: "obv_rising",
};

// A single rule condition
export interface RuleCondition {
  id: string;
  indicatorId: string; // Which indicator this condition refers to
  condition: SignalCondition;
}

// Entry/Exit rule configuration
export interface TradeRule {
  conditions: RuleCondition[];
  logic: LogicOperator; // How to combine: AND = all must trigger, OR = any triggers
}

// Available signals per indicator type
export const INDICATOR_SIGNALS: Record<
  MultiIndicatorType,
  { value: SignalCondition; label: string; direction: "long" | "short" | "exit" }[]
> = {
  ma: [
    { value: "ma_cross_up", label: "Golden cross", direction: "long" },
    { value: "ma_cross_down", label: "Death cross", direction: "short" },
    { value: "ma_fast_above_slow", label: "Fast MA above slow (regime)", direction: "long" },
    { value: "ma_fast_below_slow", label: "Fast MA below slow (regime)", direction: "short" },
  ],
  ema: [
    { value: "ema_cross_up", label: "EMA cross up", direction: "long" },
    { value: "ema_cross_down", label: "EMA cross down", direction: "short" },
    { value: "ema_fast_above_slow", label: "Fast EMA above slow (regime)", direction: "long" },
    { value: "ema_fast_below_slow", label: "Fast EMA below slow (regime)", direction: "short" },
  ],
  atr: [
    { value: "atr_rising", label: "ATR Rising", direction: "long" },
    { value: "atr_falling", label: "ATR Falling", direction: "short" },
  ],
  rsi: [
    { value: "rsi_oversold", label: "RSI Oversold (<30)", direction: "long" },
    { value: "rsi_overbought", label: "RSI Overbought (>70)", direction: "short" },
  ],
  sr: [
    { value: "sr_breakout_up", label: "Breakout Up", direction: "long" },
    { value: "sr_breakout_down", label: "Breakout Down", direction: "short" },
    { value: "sr_bounce_up", label: "Reversal from Support", direction: "long" },
    { value: "sr_bounce_down", label: "Reversal from Resistance", direction: "short" },
  ],
  macd: [
    { value: "macd_cross_up", label: "MACD cross up", direction: "long" },
    { value: "macd_cross_down", label: "MACD cross down", direction: "short" },
    { value: "macd_above_signal", label: "MACD above signal (regime)", direction: "long" },
    { value: "macd_below_signal", label: "MACD below signal (regime)", direction: "short" },
  ],
  boll: [
    { value: "boll_touch_lower", label: "Touch Lower Band", direction: "long" },
    { value: "boll_touch_upper", label: "Touch Upper Band", direction: "short" },
  ],
  donchian: [
    { value: "donchian_breakout_up", label: "Breakout Above Upper", direction: "long" },
    { value: "donchian_breakout_down", label: "Breakout Below Lower", direction: "short" },
    { value: "donchian_touch_lower", label: "Touch Lower Band", direction: "long" },
    { value: "donchian_touch_upper", label: "Touch Upper Band", direction: "short" },
  ],
  williams: [
    { value: "williams_oversold", label: "Oversold (<-80)", direction: "long" },
    { value: "williams_overbought", label: "Overbought (>-20)", direction: "short" },
  ],
  obv: [
    { value: "obv_rising", label: "OBV Rising", direction: "long" },
    { value: "obv_falling", label: "OBV Falling", direction: "short" },
  ],
};

// Default parameters for each indicator type
export const DEFAULT_INDICATOR_PARAMS: Record<MultiIndicatorType, IndicatorConfig["params"]> = {
  ma: { fast_period: 10, slow_period: 20 },
  ema: { fast_period: 12, slow_period: 26 },
  atr: { atr_period: 14 },
  rsi: { rsi_period: 14, overbought: 70, oversold: 30 },
  sr: { sensitivity: 0.5, style: "breakout" },
  macd: { fast_ema: 12, slow_ema: 26, signal_period: 9 },
  boll: { bb_period: 20, bb_std: 2 },
  donchian: { dc_period: 20 },
  williams: { wr_period: 14, oversold: -80, overbought: -20 },
  obv: {}, // OBV doesn't require parameters
};

// Indicator display info
export const INDICATOR_INFO: Record<MultiIndicatorType, { label: string; description: string }> = {
  ma: {
    label: "SMA",
    description: "Golden/death cross or fast/slow regime (entry on regime change)",
  },
  ema: {
    label: "EMA",
    description: "Cross signals or fast/slow regime (entry on regime change)",
  },
  atr: { label: "ATR", description: "Average True Range (volatility/stop-loss sizing)" },
  rsi: { label: "RSI", description: "Overbought/Oversold oscillator" },
  sr: { label: "Support/Resistance", description: "S/R level breakout/bounce" },
  macd: {
    label: "MACD",
    description: "MACD/signal crosses or regime (entry on regime change)",
  },
  boll: { label: "Bollinger Bands", description: "Volatility-based bands" },
  donchian: {
    label: "Donchian Channels",
    description: "High/Low breakout ranges (Turtle Trading)",
  },
  williams: { label: "Williams %R", description: "Momentum oscillator for overbought/oversold" },
  obv: { label: "OBV", description: "On-Balance Volume (cumulative volume indicator)" },
};

/** Mirrors Backend ExitRules / MultiIndicatorBacktestParams.exit_rules. */
export interface MultiIndicatorExitRules {
  tp: number | null;
  sl: number | null;
  opposite_signal: boolean;
  max_holding_candles?: number;
  /** Optional: same shape as entry rules; shared exit rule for both sides when set. */
  signal_exit?: TradeRule | null;
  /** Optional: indicator exit for LONG positions. */
  signal_exit_long?: TradeRule | null;
  /** Optional: indicator exit for SHORT positions. */
  signal_exit_short?: TradeRule | null;
}

// Multi-indicator backtest params (new format for backend)
export interface MultiIndicatorBacktestParams {
  symbol: string;
  timeframe: string;
  // Money Management
  asset_class: AssetClass;
  initial_capital: number;
  // Multi-indicator configuration
  indicators: IndicatorConfig[];
  // Entry rules
  entry_rules: {
    long: TradeRule;
    short: TradeRule;
  };
  exit_rules: MultiIndicatorExitRules;
  // Limit backtest to last N bars (default on backend: 1000).
  lookback_bars?: number;
}

// Backend API response format for trades
export interface Trade {
  id: string;
  entry_time: number; // Unix timestamp
  exit_time: number; // Unix timestamp
  entry_price: number;
  exit_price: number;
  type: "LONG" | "SHORT";
  size: number; // Shares/Lots/Units
  pnl: number; // PnL in $
  pnl_percent: number; // PnL in %
  pnl_pct?: number; // Legacy field (optional)
}

// Backend API response format
export interface BacktestResult {
  total_return: number;
  win_rate: number;
  max_drawdown: number;
  sharpe_ratio: number;
  total_trades: number;
  profit_factor: number;
  trades: Trade[];
}

// Indicator Types
export type IndicatorType =
  | "sma"
  | "ema"
  | "macd"
  | "rsi"
  | "bollinger"
  | "atr"
  | "donchian"
  | "williams"
  | "obv";

export interface Indicator {
  id: string;
  type: IndicatorType;
  params: Record<string, number>;
  color?: string;
}

// Timeframe Options (full list; use TIMEFRAMES_VISIBLE for UI — 1m hidden until stable)
export const TIMEFRAMES = [
  { value: "1m", label: "1m" },
  { value: "5m", label: "5m" },
  { value: "15m", label: "15m" },
  { value: "30m", label: "30m" },
  { value: "1h", label: "1H" },
  { value: "4h", label: "4H" },
  { value: "1d", label: "1D" },
  { value: "1w", label: "1W" },
] as const;

/** Timeframes shown in the main chart UI. Excludes 1m until stable. */
export const TIMEFRAMES_VISIBLE = TIMEFRAMES.filter((tf) => tf.value !== "1m");

// Indicators available for strategy lab (synced with chart)
export const STRATEGY_INDICATORS: { value: StrategyType; label: string }[] = [
  { value: "ma_cross", label: "MA" },
  { value: "rsi", label: "RSI" },
  { value: "breakout", label: "S/R" },
];

// Legacy export for backwards compatibility
export const STRATEGIES = STRATEGY_INDICATORS;

// Indicators that use the old toggle system (oscillators only)
export const INDICATORS: { value: IndicatorType; label: string }[] = [
  { value: "ema", label: "EMA" },
  { value: "macd", label: "MACD" },
  { value: "rsi", label: "RSI" },
  { value: "bollinger", label: "Bollinger Bands" },
  { value: "atr", label: "ATR" },
];
