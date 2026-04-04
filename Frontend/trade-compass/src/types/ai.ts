// AI Agent conversation types — mirrors Backend/src/models/ai_schemas.py

import type { BacktestResult, IndicatorConfig, Trade, TradeRule } from "./trading";

/** Mirrors Backend `AgentModelMode` — agent chat only. */
export type AgentModelMode = "standard" | "reasoning";

export interface AgentMessage {
  role: "user" | "assistant" | "tool";
  content: string | null;
}

export interface AgentToolCallInfo {
  tool_name: string;
  arguments: Record<string, unknown>;
  success: boolean;
  error: string | null;
}

export interface BacktestResultSummary {
  total_trades: number;
  win_rate: number;
  total_return: number;
  max_drawdown: number;
  sharpe_ratio: number;
  profit_factor: number;
  strategy_description: string;
  trades: Trade[];
}

export interface AgentRequest {
  symbol: string;
  timeframe: string;
  goal: string;
  conversation_history: AgentMessage[];
  model_mode?: AgentModelMode;
}

export interface AgentResponse {
  symbol: string;
  timeframe: string;
  response: string;
  tool_calls_made: AgentToolCallInfo[];
  backtest_results: BacktestResultSummary[];
  iterations: number;
  log_id: string | null;
}

// ---------------------------------------------------------------------------
// AI → Chart / Strategy Lab sync
// ---------------------------------------------------------------------------

export interface AIStrategyConfig {
  indicators: IndicatorConfig[];
  backtestResult: BacktestResult;
  entryRules?: { long: TradeRule; short: TradeRule };
  exitRules?: {
    tp: number | null;
    sl: number | null;
    opposite_signal: boolean;
    max_holding_candles?: number;
    /** Same shape as backend exit_rules; optional indicator exits from AI tool calls. */
    signal_exit?: TradeRule | null;
    signal_exit_long?: TradeRule | null;
    signal_exit_short?: TradeRule | null;
  };
}

// ---------------------------------------------------------------------------
// Frontend-only chat UI types
// ---------------------------------------------------------------------------

export type ChatMessageRole = "user" | "assistant";

export interface ChatMessage {
  id: string;
  role: ChatMessageRole;
  content: string;
  timestamp: number;
  messageType?: "chat" | "full_analysis";
  toolCalls?: AgentToolCallInfo[];
  backtestResults?: BacktestResultSummary[];
  iterations?: number;
  isLoading?: boolean;
  logId?: string | null;
}

// ---------------------------------------------------------------------------
// Conversation persistence types
// ---------------------------------------------------------------------------

export interface ConversationSummary {
  id: string;
  title: string;
  symbol: string | null;
  timeframe: string | null;
  model_mode: AgentModelMode;
  created_at: string;
  updated_at: string;
}

export interface PersistedMessage {
  id: string;
  role: ChatMessageRole;
  content: string;
  message_type: "chat" | "full_analysis";
  sequence: number;
  tool_calls: AgentToolCallInfo[] | null;
  backtest_results: BacktestResultSummary[] | null;
  iterations: number | null;
  log_id: string | null;
  created_at: string;
}

export interface ConversationDetail {
  id: string;
  title: string;
  symbol: string | null;
  timeframe: string | null;
  model_mode: AgentModelMode;
  created_at: string;
  updated_at: string;
  messages: PersistedMessage[];
}
