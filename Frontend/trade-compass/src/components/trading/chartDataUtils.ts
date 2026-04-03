// Pure utility functions and shared types for the TradingChart component tree.
// Extracted from TradingChart.tsx to keep per-file line counts manageable.

// Type for hovered candle info panel
export interface HoveredCandleInfo {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  entryPrice?: number;
  exitPrice?: number;
  tradeType?: "LONG" | "SHORT";
}

export function hoveredCandlePanelEqual(
  a: HoveredCandleInfo | null,
  b: HoveredCandleInfo | null,
): boolean {
  if (a === b) return true;
  if (a === null || b === null) return false;
  return (
    a.time === b.time &&
    a.open === b.open &&
    a.high === b.high &&
    a.low === b.low &&
    a.close === b.close &&
    a.entryPrice === b.entryPrice &&
    a.exitPrice === b.exitPrice &&
    a.tradeType === b.tradeType
  );
}

// Indicator colors
export const INDICATOR_COLORS: Record<string, string> = {
  ema_fast: "#6366f1",
  ema_slow: "#a5b4fc",
  sma_fast: "#f59e0b",
  sma_slow: "#8b5cf6",
  macd: "#3b82f6",
  signal: "#f97316",
  histogram_positive: "#22c55e",
  histogram_negative: "#ef4444",
  rsi: "#eab308",
  atr: "#f97316",
  williams: "#a855f7",
};

// OBV custom price formatter (K units, no decimals)
export const OBV_PRICE_FORMAT = {
  type: "custom" as const,
  formatter: (price: number) => {
    if (price >= 1000) {
      return `${Math.round(price / 1000)}K`;
    }
    return Math.round(price).toString();
  },
  minMove: 1,
};

// Helper function to sort and deduplicate chart data by time
export function sortAndDeduplicateData<T extends { time: any }>(
  data: T[],
  getValue?: (item: T) => number,
): T[] {
  if (data.length === 0) return data;

  // Sort by time
  const sorted = [...data].sort((a, b) => {
    const timeA = typeof a.time === "number" ? a.time : Number(a.time);
    const timeB = typeof b.time === "number" ? b.time : Number(b.time);
    return timeA - timeB;
  });

  // Remove duplicates (keep last occurrence if getValue provided, otherwise first)
  const seen = new Map<number, T>();
  for (const item of sorted) {
    const time = typeof item.time === "number" ? item.time : Number(item.time);
    if (!seen.has(time)) {
      seen.set(time, item);
    } else if (getValue) {
      // Keep the one with the latest value (for cases where same time has different values)
      const existing = seen.get(time)!;
      const existingValue = getValue(existing);
      const newValue = getValue(item);
      if (newValue > existingValue) {
        seen.set(time, item);
      }
    }
  }

  return Array.from(seen.values());
}

export function getMaxSeriesPoints(container: HTMLElement | null, multiplier = 2): number {
  const width = container?.clientWidth ?? 800;
  return Math.max(300, Math.floor(width * multiplier));
}

export function downsampleLineData<T extends { time: any }>(
  data: T[],
  getValue: (item: T) => number,
  maxPoints: number,
): T[] {
  if (data.length <= maxPoints) return data;
  const bucketSize = Math.ceil(data.length / maxPoints);
  const result: T[] = [];

  for (let i = 0; i < data.length; i += bucketSize) {
    const bucket = data.slice(i, i + bucketSize);
    if (bucket.length === 0) continue;

    let minItem = bucket[0];
    let maxItem = bucket[0];
    let minValue = getValue(minItem);
    let maxValue = minValue;

    for (let j = 1; j < bucket.length; j++) {
      const item = bucket[j];
      const value = getValue(item);
      if (value < minValue) {
        minValue = value;
        minItem = item;
      }
      if (value > maxValue) {
        maxValue = value;
        maxItem = item;
      }
    }

    if (minItem.time === maxItem.time) {
      result.push(minItem);
    } else {
      const minTime = typeof minItem.time === "number" ? minItem.time : Number(minItem.time);
      const maxTime = typeof maxItem.time === "number" ? maxItem.time : Number(maxItem.time);
      if (minTime < maxTime) {
        result.push(minItem, maxItem);
      } else {
        result.push(maxItem, minItem);
      }
    }
  }

  return result;
}

export function prepareLineSeriesData<T extends { time: any }>(
  data: T[],
  getValue: (item: T) => number,
  maxPoints: number,
): T[] {
  const sorted = sortAndDeduplicateData(data, getValue);
  return downsampleLineData(sorted, getValue, maxPoints);
}
