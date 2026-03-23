import { useMemo } from "react";
import type { Candle, IndicatorRange, IndicatorType } from "@/types/trading";
import type { IndicatorCustomParams, IndicatorDataPoint } from "@/types/indicators";
import {
  calculateATR,
  calculateBollinger,
  calculateDonchian,
  calculateEMA,
  calculateMACD,
  calculateOBV,
  calculateRSI,
  calculateSMA,
  calculateWilliamsR,
} from "@/utils/indicators";

function buildTimeIndex(series: IndicatorDataPoint[]): Map<number, IndicatorDataPoint> {
  const m = new Map<number, IndicatorDataPoint>();
  for (const p of series) m.set(p.time, p);
  return m;
}

function mergeFastSlow(
  fast: IndicatorDataPoint[],
  slow: IndicatorDataPoint[],
): IndicatorDataPoint[] {
  const slowMap = buildTimeIndex(slow);
  const merged: IndicatorDataPoint[] = [];
  for (const f of fast) {
    merged.push({
      time: f.time,
      value: f.value,
      alt: slowMap.get(f.time)?.value,
    });
  }
  return merged;
}

function trimToRange(points: IndicatorDataPoint[], range?: IndicatorRange): IndicatorDataPoint[] {
  if (!range?.from && !range?.to) return points;
  const from = range?.from ?? Number.NEGATIVE_INFINITY;
  const to = range?.to ?? Number.POSITIVE_INFINITY;
  return points.filter((p) => p.time >= from && p.time <= to);
}

function warmupBars(active: IndicatorType[], params?: IndicatorCustomParams): number {
  let w = 0;

  if (active.includes("sma")) {
    w = Math.max(w, params?.sma?.fast ?? 10, params?.sma?.slow ?? 20);
  }
  if (active.includes("ema")) {
    w = Math.max(w, params?.ema?.fast ?? 12, params?.ema?.slow ?? 26);
  }
  if (active.includes("rsi")) {
    w = Math.max(w, params?.rsi?.period ?? 14);
  }
  if (active.includes("macd")) {
    const fast = params?.macd?.fast ?? 12;
    const slow = params?.macd?.slow ?? 26;
    const signal = params?.macd?.signal ?? 9;
    w = Math.max(w, slow + signal);
  }
  if (active.includes("bollinger")) {
    w = Math.max(w, params?.bollinger?.period ?? 20);
  }
  if (active.includes("atr")) {
    w = Math.max(w, params?.atr?.period ?? 14);
  }
  if (active.includes("donchian")) {
    w = Math.max(w, params?.donchian?.period ?? 20);
  }
  if (active.includes("williams")) {
    w = Math.max(w, params?.williams?.period ?? 14);
  }
  // obv warmup is 1 bar
  if (active.includes("obv")) {
    w = Math.max(w, 1);
  }

  return w;
}

function sliceCandlesForRange(
  candles: Candle[],
  range?: IndicatorRange,
  warmup: number = 0,
): Candle[] {
  if (!candles.length) return [];
  if (!range?.from && !range?.to) return candles;

  const from = range?.from ?? candles[0].time;
  const to = range?.to ?? candles[candles.length - 1].time;

  // find indices
  let fromIdx = 0;
  while (fromIdx < candles.length && candles[fromIdx].time < from) fromIdx++;
  let toIdx = candles.length - 1;
  while (toIdx >= 0 && candles[toIdx].time > to) toIdx--;

  fromIdx = Math.max(0, fromIdx - warmup);
  toIdx = Math.max(fromIdx, toIdx);

  return candles.slice(fromIdx, toIdx + 1);
}

/**
 * Local (client-side) indicator computation from candle data.
 * Returns the same `indicatorData` shape that TradingChart expects,
 * without calling backend indicator endpoints.
 */
export function useLocalIndicators(
  activeIndicators: IndicatorType[],
  candles: Candle[],
  customParams?: IndicatorCustomParams,
  range?: IndicatorRange,
): { data: Partial<Record<IndicatorType, IndicatorDataPoint[]>> } {
  const data = useMemo(() => {
    if (!candles.length || activeIndicators.length === 0) return {};

    const w = warmupBars(activeIndicators, customParams);
    const slice = sliceCandlesForRange(candles, range, w);

    const out: Partial<Record<IndicatorType, IndicatorDataPoint[]>> = {};

    if (activeIndicators.includes("rsi")) {
      const p = customParams?.rsi?.period ?? 14;
      out.rsi = trimToRange(calculateRSI(slice, p), range);
    }

    if (activeIndicators.includes("macd")) {
      const fast = customParams?.macd?.fast ?? 12;
      const slow = customParams?.macd?.slow ?? 26;
      const signal = customParams?.macd?.signal ?? 9;
      out.macd = trimToRange(calculateMACD(slice, fast, slow, signal), range);
    }

    if (activeIndicators.includes("bollinger")) {
      const period = customParams?.bollinger?.period ?? 20;
      const std = customParams?.bollinger?.std ?? 2;
      out.bollinger = trimToRange(calculateBollinger(slice, period, std), range);
    }

    if (activeIndicators.includes("atr")) {
      const period = customParams?.atr?.period ?? 14;
      out.atr = trimToRange(calculateATR(slice, period), range);
    }

    if (activeIndicators.includes("donchian")) {
      const period = customParams?.donchian?.period ?? 20;
      out.donchian = trimToRange(calculateDonchian(slice, period), range);
    }

    if (activeIndicators.includes("williams")) {
      const period = customParams?.williams?.period ?? 14;
      out.williams = trimToRange(calculateWilliamsR(slice, period), range);
    }

    if (activeIndicators.includes("obv")) {
      out.obv = trimToRange(calculateOBV(slice), range);
    }

    if (activeIndicators.includes("sma")) {
      const fastP = customParams?.sma?.fast ?? 10;
      const slowP = customParams?.sma?.slow ?? 20;
      const merged = mergeFastSlow(calculateSMA(slice, fastP), calculateSMA(slice, slowP));
      out.sma = trimToRange(merged, range);
    }

    if (activeIndicators.includes("ema")) {
      const fastP = customParams?.ema?.fast ?? 12;
      const slowP = customParams?.ema?.slow ?? 26;
      const merged = mergeFastSlow(calculateEMA(slice, fastP), calculateEMA(slice, slowP));
      out.ema = trimToRange(merged, range);
    }

    return out;
  }, [activeIndicators, candles, customParams, range]);

  return { data };
}
