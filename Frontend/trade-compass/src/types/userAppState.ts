import type { ChartType, IndicatorConfig, TradeRule } from "@/types/trading";

/**
 * User's saved symbol for the symbol panel (add/remove from list).
 */
export interface SavedSymbol {
  symbol: string;
  name?: string;
}

/**
 * Persisted app state stored in Supabase user_app_state.payload.
 * Load on app open; save on visibility change and logout.
 */
export interface UserAppStatePayload {
  symbol?: string;
  timeframe?: string;
  savedSymbols?: SavedSymbol[];
  strategyIndicators?: IndicatorConfig[];
  supportOffset?: number;
  resistanceOffset?: number;
  sensitivity?: number;
  showSRLines?: boolean;
  /** Strategy Lab sheet open state; restore when tab back in */
  isLabOpen?: boolean;
  /** Symbol panel sheet open state */
  isSymbolPanelOpen?: boolean;
  /** AI Analysis panel open state */
  isAIPanelOpen?: boolean;
  /** Chart scroll/pan position (logical range) so it restores when tab back in */
  chartVisibleRange?: { from: number; to: number };
  /** Price series display type (candlestick, bar, or line) */
  chartType?: ChartType;

  // ── Strategy Lab settings (persisted so they survive tab switch / refresh) ──
  longRule?: TradeRule;
  shortRule?: TradeRule;
  /** Custom indicator exits when "Exit on Opposite Signal" is enabled (optional; empty = flipped entry). */
  longExitRule?: TradeRule;
  shortExitRule?: TradeRule;
  tradeLong?: boolean;
  tradeShort?: boolean;
  initialCapital?: number;
  lookbackBars?: string;
  tp?: number | null;
  sl?: number | null;
  oppositeSignal?: boolean;
  maxHoldingCandles?: number;
  strategyStep?: 1 | 2 | 3;
}
