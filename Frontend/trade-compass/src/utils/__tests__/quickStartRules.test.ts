import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { HistoricalParamsRow } from "@/hooks/useHistoricalParams";
import {
  defaultEntryRulesForIndicator,
  defaultExitRulesForIndicator,
  mapBackendStrategyToIndicatorType,
  pickBestHistoricalRow,
  quickStartEntryRulesForIndicator,
  quickStartExitRulesForIndicator,
} from "../quickStartRules";

function row(
  partial: Partial<HistoricalParamsRow> & { best_strategy: string },
): HistoricalParamsRow {
  return {
    ticker: "AAPL",
    best_strategy: partial.best_strategy,
    total_return: partial.total_return ?? 0,
    sharpe_ratio: partial.sharpe_ratio ?? 0,
    max_drawdown: partial.max_drawdown ?? 0,
    parameters: partial.parameters ?? {},
    last_updated: partial.last_updated ?? "2024-01-01",
    timeframe: partial.timeframe ?? "1H",
    bars_tested: partial.bars_tested ?? 1000,
    data_start: partial.data_start ?? "2020-01-01",
    data_end: partial.data_end ?? "2024-01-01",
  };
}

describe("mapBackendStrategyToIndicatorType", () => {
  it("maps MA and MACD (case-insensitive)", () => {
    expect(mapBackendStrategyToIndicatorType("MA")).toBe("ma");
    expect(mapBackendStrategyToIndicatorType(" ma ")).toBe("ma");
    expect(mapBackendStrategyToIndicatorType("macd")).toBe("macd");
  });

  it("returns null for unsupported strategies", () => {
    expect(mapBackendStrategyToIndicatorType("RSI")).toBeNull();
  });
});

describe("pickBestHistoricalRow", () => {
  it("picks highest sharpe among MA/MACD rows", () => {
    const rows = [
      row({ best_strategy: "MA", sharpe_ratio: 1 }),
      row({ best_strategy: "MACD", sharpe_ratio: 2.5 }),
      row({ best_strategy: "MA", sharpe_ratio: 0.5 }),
    ];
    expect(pickBestHistoricalRow(rows)?.best_strategy).toBe("MACD");
  });

  it("returns null when no supported rows", () => {
    expect(pickBestHistoricalRow([row({ best_strategy: "RSI", sharpe_ratio: 9 })])).toBeNull();
  });
});

describe("defaultEntryRulesForIndicator", () => {
  beforeEach(() => {
    vi.spyOn(Date, "now").mockReturnValue(1_700_000_000_000);
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("uses first long and first short signals for ma", () => {
    const { longRule, shortRule } = defaultEntryRulesForIndicator("ind-1", "ma");
    expect(longRule.conditions).toEqual([
      { id: "qs-long-1700000000000", indicatorId: "ind-1", condition: "ma_cross_up" },
    ]);
    expect(shortRule.conditions).toEqual([
      { id: "qs-short-1700000000000", indicatorId: "ind-1", condition: "ma_cross_down" },
    ]);
  });
});

describe("defaultExitRulesForIndicator", () => {
  beforeEach(() => {
    vi.spyOn(Date, "now").mockReturnValue(1_700_000_000_000);
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("close long uses first short signal; close short uses first long (ma)", () => {
    const { longExitRule, shortExitRule } = defaultExitRulesForIndicator("ind-1", "ma");
    expect(longExitRule.conditions).toEqual([
      { id: "qs-exit-long-1700000000000", indicatorId: "ind-1", condition: "ma_cross_down" },
    ]);
    expect(shortExitRule.conditions).toEqual([
      { id: "qs-exit-short-1700000000000", indicatorId: "ind-1", condition: "ma_cross_up" },
    ]);
  });

  it("sr uses first breakout-style signals in INDICATOR_SIGNALS order", () => {
    const { longExitRule, shortExitRule } = defaultExitRulesForIndicator("x", "sr");
    expect(longExitRule.conditions[0]?.condition).toBe("sr_breakout_down");
    expect(shortExitRule.conditions[0]?.condition).toBe("sr_breakout_up");
  });

  it("donchian uses first long/short in list (breakout pair)", () => {
    const { longExitRule, shortExitRule } = defaultExitRulesForIndicator("x", "donchian");
    expect(longExitRule.conditions[0]?.condition).toBe("donchian_breakout_down");
    expect(shortExitRule.conditions[0]?.condition).toBe("donchian_breakout_up");
  });

  it("exit conditions reference the same indicator id as entry would need", () => {
    const id = "qs-ma-123";
    const entry = defaultEntryRulesForIndicator(id, "macd");
    const exit = defaultExitRulesForIndicator(id, "macd");
    expect(entry.longRule.conditions[0]?.indicatorId).toBe(id);
    expect(exit.longExitRule.conditions[0]?.indicatorId).toBe(id);
    expect(exit.shortExitRule.conditions[0]?.indicatorId).toBe(id);
  });
});

describe("quickStartEntryRulesForIndicator", () => {
  beforeEach(() => {
    vi.spyOn(Date, "now").mockReturnValue(1_700_000_000_000);
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("uses regime signals for ma (not crossover events)", () => {
    const { longRule, shortRule } = quickStartEntryRulesForIndicator("ind-1", "ma");
    expect(longRule.conditions).toEqual([
      { id: "qs-long-1700000000000", indicatorId: "ind-1", condition: "ma_fast_above_slow" },
    ]);
    expect(shortRule.conditions).toEqual([
      { id: "qs-short-1700000000000", indicatorId: "ind-1", condition: "ma_fast_below_slow" },
    ]);
  });

  it("uses regime signals for macd", () => {
    const { longRule, shortRule } = quickStartEntryRulesForIndicator("ind-1", "macd");
    expect(longRule.conditions[0]?.condition).toBe("macd_above_signal");
    expect(shortRule.conditions[0]?.condition).toBe("macd_below_signal");
  });

  it("falls back to default (crossover) signals for unmapped types", () => {
    const { longRule, shortRule } = quickStartEntryRulesForIndicator("ind-1", "rsi");
    expect(longRule.conditions[0]?.condition).toBe("rsi_oversold");
    expect(shortRule.conditions[0]?.condition).toBe("rsi_overbought");
  });
});

describe("quickStartExitRulesForIndicator", () => {
  beforeEach(() => {
    vi.spyOn(Date, "now").mockReturnValue(1_700_000_000_000);
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("close-long uses opposite regime signal for ma", () => {
    const { longExitRule, shortExitRule } = quickStartExitRulesForIndicator("ind-1", "ma");
    expect(longExitRule.conditions[0]?.condition).toBe("ma_fast_below_slow");
    expect(shortExitRule.conditions[0]?.condition).toBe("ma_fast_above_slow");
  });

  it("close-long uses opposite regime signal for macd", () => {
    const { longExitRule, shortExitRule } = quickStartExitRulesForIndicator("ind-1", "macd");
    expect(longExitRule.conditions[0]?.condition).toBe("macd_below_signal");
    expect(shortExitRule.conditions[0]?.condition).toBe("macd_above_signal");
  });

  it("falls back to default exit for unmapped types", () => {
    const { longExitRule, shortExitRule } = quickStartExitRulesForIndicator("x", "sr");
    expect(longExitRule.conditions[0]?.condition).toBe("sr_breakout_down");
    expect(shortExitRule.conditions[0]?.condition).toBe("sr_breakout_up");
  });
});
