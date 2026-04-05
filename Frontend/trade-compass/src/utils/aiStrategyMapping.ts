import type { AIStrategyConfig, AgentToolCallInfo, BacktestResultSummary } from "@/types/ai";
import type { TradeRule } from "@/types/trading";

/** Tool names that produce backtest results. */
export const BACKTEST_TOOL_NAMES = [
  "run_backtest",
  "run_multi_indicator_backtest",
  "find_best_strategy",
  "run_quick_start_backtest",
] as const;

/**
 * Pick the best profitable backtest result and its matching tool call.
 * Returns null if no result has positive total_return.
 */
export function selectBestBacktestResult(
  results: BacktestResultSummary[],
  toolCalls: AgentToolCallInfo[],
): { result: BacktestResultSummary; toolCall: AgentToolCallInfo } | null {
  let bestIdx = -1;
  let bestSharpe = -Infinity;

  for (let i = 0; i < results.length; i++) {
    const r = results[i];
    if (r.total_return > 0 && r.sharpe_ratio > bestSharpe) {
      bestSharpe = r.sharpe_ratio;
      bestIdx = i;
    }
  }

  if (bestIdx === -1) return null;

  const toolCall = toolCalls[bestIdx] ?? toolCalls[0];
  if (!toolCall) return null;

  return { result: results[bestIdx], toolCall };
}

/**
 * Maps run_multi_indicator_backtest tool arguments to Strategy Lab entry/exit rule state.
 */
export function mapToolCallToRules(toolCall: AgentToolCallInfo): {
  entryRules?: AIStrategyConfig["entryRules"];
  exitRules?: AIStrategyConfig["exitRules"];
} {
  // Only run_multi_indicator_backtest and run_quick_start_backtest carry structured rules.
  // find_best_strategy returns top_5 summary — rules are reconstructed from template on the backend.
  if (
    toolCall.tool_name !== "run_multi_indicator_backtest" &&
    toolCall.tool_name !== "run_quick_start_backtest"
  )
    return {};
  const args = toolCall.arguments;

  const entry = args.entry_rules as Record<string, unknown> | undefined;
  const exit = args.exit_rules as Record<string, unknown> | undefined;

  let entryRules: AIStrategyConfig["entryRules"] | undefined;
  if (entry && typeof entry === "object") {
    entryRules = {
      long: (entry.long as TradeRule) ?? { conditions: [], logic: "AND" },
      short: (entry.short as TradeRule) ?? { conditions: [], logic: "AND" },
    };
  }

  let exitRules: AIStrategyConfig["exitRules"] | undefined;
  if (exit && typeof exit === "object") {
    const tpRaw = exit.tp;
    const slRaw = exit.sl;
    const maxRaw = exit.max_holding_candles;
    exitRules = {
      tp: tpRaw === null || tpRaw === undefined ? null : (tpRaw as number),
      sl: slRaw === null || slRaw === undefined ? null : (slRaw as number),
      opposite_signal: (exit.opposite_signal as boolean) ?? false,
      ...(maxRaw !== undefined && maxRaw !== null ? { max_holding_candles: Number(maxRaw) } : {}),
      ...(exit.signal_exit != null && typeof exit.signal_exit === "object"
        ? { signal_exit: exit.signal_exit as TradeRule }
        : {}),
      ...(exit.signal_exit_long != null && typeof exit.signal_exit_long === "object"
        ? { signal_exit_long: exit.signal_exit_long as TradeRule }
        : {}),
      ...(exit.signal_exit_short != null && typeof exit.signal_exit_short === "object"
        ? { signal_exit_short: exit.signal_exit_short as TradeRule }
        : {}),
    };
  }

  return { entryRules, exitRules };
}

export interface ExitRulesApplyResult {
  tp: number | null;
  sl: number | null;
  oppositeSignal: boolean;
  maxHoldingCandles?: number;
  longExitRule: TradeRule;
  shortExitRule: TradeRule;
}

/**
 * Derives Strategy Lab exit state from AI exit rules. Pass createEmptyRule from the page
 * so defaults match persisted empty rules.
 */
export function deriveExitStateFromAIExitRules(
  er: NonNullable<AIStrategyConfig["exitRules"]>,
  createEmptyRule: () => TradeRule,
): ExitRulesApplyResult {
  const sharedExit = er.signal_exit;
  const longEx = er.signal_exit_long;
  const shortEx = er.signal_exit_short;
  const hasCustomSignalExit =
    (sharedExit?.conditions?.length ?? 0) > 0 ||
    (longEx?.conditions?.length ?? 0) > 0 ||
    (shortEx?.conditions?.length ?? 0) > 0;

  const hasAnySignalExitKey =
    "signal_exit" in er || "signal_exit_long" in er || "signal_exit_short" in er;

  let longExitRule = createEmptyRule();
  let shortExitRule = createEmptyRule();
  if (hasAnySignalExitKey) {
    if (sharedExit && sharedExit.conditions.length > 0) {
      longExitRule = { ...sharedExit, conditions: [...sharedExit.conditions] };
      shortExitRule = { ...sharedExit, conditions: [...sharedExit.conditions] };
    }
    if (longEx && longEx.conditions.length > 0) {
      longExitRule = { ...longEx, conditions: [...longEx.conditions] };
    }
    if (shortEx && shortEx.conditions.length > 0) {
      shortExitRule = { ...shortEx, conditions: [...shortEx.conditions] };
    }
  }

  return {
    tp: er.tp,
    sl: er.sl,
    oppositeSignal: er.opposite_signal || hasCustomSignalExit,
    ...(er.max_holding_candles !== undefined ? { maxHoldingCandles: er.max_holding_candles } : {}),
    longExitRule,
    shortExitRule,
  };
}
