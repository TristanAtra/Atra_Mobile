import { describe, it, expect } from "vitest";
import {
  chartBarOffsetSeconds,
  chartBarOffsetSecondsUncached,
  fromChartTime,
  toChartTime,
} from "@/lib/chartTime";

describe("chartBarOffsetSeconds (America/New_York)", () => {
  it("uses -5h in Eastern Standard Time", () => {
    const jan2024Utc = 1704067200;
    expect(chartBarOffsetSeconds(jan2024Utc)).toBe(-5 * 60 * 60);
  });

  it("uses -4h in Eastern Daylight Time", () => {
    const jul2024Utc = 1720000000;
    expect(chartBarOffsetSeconds(jul2024Utc)).toBe(-4 * 60 * 60);
  });

  it("matches uncached computation for integer UTC seconds (cache invariant)", () => {
    const samples = [1_700_000_000, 1_704_067_200, 1_720_000_000, 1_742_140_800];
    for (const api of samples) {
      expect(chartBarOffsetSeconds(api)).toBe(chartBarOffsetSecondsUncached(api));
    }
  });

  it("returns stable results across repeated calls for the same second", () => {
    const t = 1_720_000_000;
    const first = chartBarOffsetSeconds(t);
    for (let i = 0; i < 20; i++) {
      expect(chartBarOffsetSeconds(t)).toBe(first);
    }
  });

  it("handles fractional apiUnixSeconds without wrongly reusing integer-second cache", () => {
    const base = 1_720_000_000;
    const a = chartBarOffsetSeconds(base + 0.25);
    const b = chartBarOffsetSecondsUncached(base + 0.25);
    expect(a).toBe(b);
    expect(chartBarOffsetSeconds(base)).toBe(chartBarOffsetSecondsUncached(base));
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

  it("matches uncached reference for integer API seconds", () => {
    const samples = [1_700_000_000, 1_742_140_800];
    for (const api of samples) {
      const uncachedOffset = chartBarOffsetSecondsUncached(api);
      expect(toChartTime(api)).toBe(api + uncachedOffset);
      expect(fromChartTime(api + uncachedOffset)).toBe(fromChartTime(toChartTime(api)));
    }
  });
});
