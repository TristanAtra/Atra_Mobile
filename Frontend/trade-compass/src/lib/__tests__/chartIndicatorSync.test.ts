import { describe, it, expect } from "vitest";
import { syncStrategyIndicatorsWithChart } from "@/lib/chartIndicatorSync";
import type { IndicatorConfig, IndicatorType } from "@/types/trading";

const defaultParams = {
  rsiParams: { period: 14, overbought: 70, oversold: 30 },
  macdParams: { fast: 12, slow: 26, signal: 9 },
  bollingerParams: { period: 20, std: 2 },
  emaParams: { fast: 12, slow: 26 },
  smaParams: { fast: 10, slow: 20 },
  atrParams: { period: 14 },
  donchianParams: { period: 20 },
  williamsParams: { period: 14, oversold: -80, overbought: -20 },
};

describe("syncStrategyIndicatorsWithChart", () => {
  it("adds a Strategy Lab row when enabling an overlay on an empty chart", () => {
    const next = syncStrategyIndicatorsWithChart([], ["rsi"] as IndicatorType[], defaultParams);
    expect(next.length).toBe(1);
    expect(next[0].type).toBe("rsi");
    expect(next[0].params.rsi_period).toBe(14);
  });

  it("preserves sr entries when toggling chart overlays", () => {
    const sr: IndicatorConfig = {
      id: "sr-1",
      type: "sr",
      label: "Support/Resistance",
      params: { sensitivity: 0.5, style: "breakout" },
    };
    const next = syncStrategyIndicatorsWithChart([sr], ["rsi"] as IndicatorType[], defaultParams);
    expect(next.some((i) => i.type === "sr")).toBe(true);
    expect(next.some((i) => i.type === "rsi")).toBe(true);
  });

  it("removes chart-linked lab rows when overlay is turned off", () => {
    const rsi: IndicatorConfig = {
      id: "rsi-1",
      type: "rsi",
      label: "RSI",
      params: { rsi_period: 14, overbought: 70, oversold: 30 },
    };
    const next = syncStrategyIndicatorsWithChart([rsi], [] as IndicatorType[], defaultParams);
    expect(next.some((i) => i.type === "rsi")).toBe(false);
  });
});
