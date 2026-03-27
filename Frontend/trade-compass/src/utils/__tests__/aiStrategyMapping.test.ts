import { describe, expect, it } from "vitest";
import type { AgentToolCallInfo } from "@/types/ai";
import type { TradeRule } from "@/types/trading";
import { deriveExitStateFromAIExitRules, mapToolCallToRules } from "@/utils/aiStrategyMapping";

const emptyRule = (): TradeRule => ({ conditions: [], logic: "AND" });

describe("mapToolCallToRules", () => {
  it("maps signal_exit_long and max_holding_candles from multi-indicator tool args", () => {
    const toolCall: AgentToolCallInfo = {
      tool_name: "run_multi_indicator_backtest",
      arguments: {
        entry_rules: {
          long: {
            conditions: [{ id: "c1", indicatorId: "i1", condition: "ma_cross_up" }],
            logic: "AND",
          },
          short: { conditions: [], logic: "AND" },
        },
        exit_rules: {
          tp: 2,
          sl: 1,
          opposite_signal: true,
          max_holding_candles: 50,
          signal_exit_long: {
            conditions: [{ id: "x1", indicatorId: "i1", condition: "ma_cross_down" }],
            logic: "OR",
          },
        },
      },
      success: true,
      error: null,
    };

    const { exitRules } = mapToolCallToRules(toolCall);
    expect(exitRules?.max_holding_candles).toBe(50);
    expect(exitRules?.signal_exit_long?.conditions[0]?.condition).toBe("ma_cross_down");
  });
});

describe("deriveExitStateFromAIExitRules", () => {
  it("enables opposite signal when custom signal exits are present", () => {
    const derived = deriveExitStateFromAIExitRules(
      {
        tp: null,
        sl: null,
        opposite_signal: false,
        signal_exit_long: {
          conditions: [{ id: "x1", indicatorId: "i1", condition: "rsi_overbought" }],
          logic: "OR",
        },
      },
      emptyRule,
    );
    expect(derived.oppositeSignal).toBe(true);
    expect(derived.longExitRule.conditions).toHaveLength(1);
    expect(derived.shortExitRule.conditions).toHaveLength(0);
  });

  it("clears custom exits when AI omits signal_exit keys", () => {
    const derived = deriveExitStateFromAIExitRules(
      {
        tp: 2,
        sl: 1,
        opposite_signal: true,
      },
      emptyRule,
    );
    expect(derived.longExitRule.conditions).toHaveLength(0);
    expect(derived.shortExitRule.conditions).toHaveLength(0);
  });
});
