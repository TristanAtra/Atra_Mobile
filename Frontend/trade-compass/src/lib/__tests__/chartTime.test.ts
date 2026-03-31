import { describe, it, expect } from "vitest";
import { chartBarOffsetSeconds, fromChartTime, toChartTime } from "@/lib/chartTime";

describe("chartBarOffsetSeconds (America/New_York)", () => {
  it("uses -5h in Eastern Standard Time", () => {
    const jan2024Utc = 1704067200;
    expect(chartBarOffsetSeconds(jan2024Utc)).toBe(-5 * 60 * 60);
  });

  it("uses -4h in Eastern Daylight Time", () => {
    const jul2024Utc = 1720000000;
    expect(chartBarOffsetSeconds(jul2024Utc)).toBe(-4 * 60 * 60);
  });
});

describe("toChartTime / fromChartTime", () => {
  it("round-trips API Unix seconds", () => {
    const samples = [1_700_000_000, 1_742_140_800, Math.floor(Date.now() / 1000)];
    for (const api of samples) {
      const chart = toChartTime(api);
      expect(fromChartTime(chart)).toBe(api);
      expect(toChartTime(fromChartTime(chart))).toBe(chart);
    }
  });
});
