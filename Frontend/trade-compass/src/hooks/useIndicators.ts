import { useEffect, useMemo, useState } from "react";
import { useQuery, keepPreviousData } from "@tanstack/react-query";
import { authFetch } from "@/lib/authFetch";
import { getFeatureFlag } from "@/config/featureFlags";
import { logger } from "@/lib/logger";
import type { IndicatorType, IndicatorRange } from "@/types/trading";
import type { IndicatorCustomParams, IndicatorDataPoint } from "@/types/indicators";
import type { IndicatorConfig } from "@/types/trading"; // for params typing hints (optional)

export type { IndicatorDataPoint, IndicatorCustomParams };

interface BatchIndicatorItem {
  key?: string;
  type: string;
  params?: Record<string, number>;
}

interface BatchIndicatorResponse {
  data: Record<string, IndicatorDataPoint[]>;
  errors?: Array<{ key?: string; type: string; message: string }>;
}

async function fetchIndicator(
  type: IndicatorType,
  symbol: string,
  timeframe: string,
  params?: Record<string, number>,
  range?: IndicatorRange,
  signal?: AbortSignal,
): Promise<IndicatorDataPoint[]> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 5000);

  if (signal) {
    if (signal.aborted) {
      clearTimeout(timeout);
      throw new DOMException("Aborted", "AbortError");
    }
    signal.addEventListener("abort", () => {
      clearTimeout(timeout);
      controller.abort();
    });
  }

  const start = performance.now();
  const warmupEnabled = getFeatureFlag("indicatorWarmup");

  try {
    const searchParams = new URLSearchParams();

    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        searchParams.append(key, value.toString());
      });
    }
    if (range?.from !== undefined) {
      searchParams.append("from", range.from.toString());
    }
    if (range?.to !== undefined) {
      searchParams.append("to", range.to.toString());
    }
    if (!warmupEnabled) {
      searchParams.append("warmup", "false");
    }

    const queryString = searchParams.toString() ? `?${searchParams}` : "";

    const response = await authFetch(`/indicators/${type}/${symbol}/${timeframe}${queryString}`, {
      signal: controller.signal,
    });

    clearTimeout(timeout);

    if (!response.ok) {
      throw new Error(`Failed to fetch ${type} indicator: ${response.statusText}`);
    }

    const payload = await response.json();
    const durationMs = Math.round(performance.now() - start);
    logger.debug("[Indicator Fetch]", {
      type,
      symbol,
      timeframe,
      from: range?.from,
      to: range?.to,
      points: Array.isArray(payload) ? payload.length : 0,
      ms: durationMs,
    });
    return payload;
  } catch (error) {
    clearTimeout(timeout);
    throw error;
  }
}

async function fetchIndicatorBatch(
  symbol: string,
  timeframe: string,
  indicators: BatchIndicatorItem[],
  range?: IndicatorRange,
  signal?: AbortSignal,
): Promise<BatchIndicatorResponse> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 10000);

  if (signal) {
    if (signal.aborted) {
      clearTimeout(timeout);
      throw new DOMException("Aborted", "AbortError");
    }
    signal.addEventListener("abort", () => {
      clearTimeout(timeout);
      controller.abort();
    });
  }

  const start = performance.now();
  const warmupEnabled = getFeatureFlag("indicatorWarmup");

  try {
    const payload = {
      symbol,
      timeframe,
      indicators,
      ...(range?.from !== undefined ? { from: range.from } : {}),
      ...(range?.to !== undefined ? { to: range.to } : {}),
      ...(warmupEnabled ? {} : { warmup: false }),
    };

    const response = await authFetch(`/indicators/batch`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
      signal: controller.signal,
    });

    clearTimeout(timeout);

    if (!response.ok) {
      throw new Error(`Failed to fetch indicator batch: ${response.statusText}`);
    }

    const data = (await response.json()) as BatchIndicatorResponse;
    const durationMs = Math.round(performance.now() - start);
    logger.debug("[Indicator Batch Fetch]", {
      symbol,
      timeframe,
      from: range?.from,
      to: range?.to,
      indicators: indicators.length,
      ms: durationMs,
      errors: data.errors?.length ?? 0,
    });
    return data;
  } catch (error) {
    clearTimeout(timeout);
    throw error;
  }
}

export function useIndicator(
  type: IndicatorType | null,
  symbol: string,
  timeframe: string,
  enabled = true,
  range?: IndicatorRange,
) {
  return useQuery({
    queryKey: ["indicator", type, symbol, timeframe, range?.from ?? null, range?.to ?? null],
    queryFn: ({ signal }) => fetchIndicator(type!, symbol, timeframe, undefined, range, signal),
    staleTime: 30000,
    enabled: enabled && !!type && !!symbol && !!timeframe,
    retry: 1,
  });
}

// Individual hooks for each indicator type - avoids hooks in loops
export function useIndicatorData(
  activeIndicators: IndicatorType[],
  symbol: string,
  timeframe: string,
  customParams?: IndicatorCustomParams,
  range?: IndicatorRange,
) {
  const rangeKey = [range?.from ?? null, range?.to ?? null];

  // SMA crossover: fetch separate fast/slow lines using explicit period param
  const smaFastPeriod = customParams?.sma?.fast ?? 10;
  const smaSlowPeriod = customParams?.sma?.slow ?? 20;

  const smaFast = useQuery({
    queryKey: ["indicator", "sma_fast", symbol, timeframe, smaFastPeriod, ...rangeKey],
    queryFn: ({ signal }) =>
      fetchIndicator("sma", symbol, timeframe, { period: smaFastPeriod }, range, signal),
    staleTime: 30000,
    enabled: activeIndicators.includes("sma") && !!symbol && !!timeframe,
    retry: 1,
    placeholderData: keepPreviousData,
  });

  const smaSlow = useQuery({
    queryKey: ["indicator", "sma_slow", symbol, timeframe, smaSlowPeriod, ...rangeKey],
    queryFn: ({ signal }) =>
      fetchIndicator("sma", symbol, timeframe, { period: smaSlowPeriod }, range, signal),
    staleTime: 30000,
    enabled: activeIndicators.includes("sma") && !!symbol && !!timeframe,
    retry: 1,
    placeholderData: keepPreviousData,
  });

  const ema = useQuery({
    // Single-line EMA (legacy) - kept for backwards compatibility but not used for crossover
    queryKey: ["indicator", "ema", symbol, timeframe, ...rangeKey],
    queryFn: ({ signal }) => fetchIndicator("ema", symbol, timeframe, undefined, range, signal),
    staleTime: 30000,
    enabled: false,
    retry: 1,
    placeholderData: keepPreviousData,
  });

  // EMA crossover: fetch separate fast/slow lines using explicit period param
  const emaFastPeriod = customParams?.ema?.fast ?? 12;
  const emaSlowPeriod = customParams?.ema?.slow ?? 26;

  const emaFast = useQuery({
    queryKey: ["indicator", "ema_fast", symbol, timeframe, emaFastPeriod, ...rangeKey],
    queryFn: ({ signal }) =>
      fetchIndicator("ema", symbol, timeframe, { period: emaFastPeriod }, range, signal),
    staleTime: 30000,
    enabled: activeIndicators.includes("ema") && !!symbol && !!timeframe,
    retry: 1,
    placeholderData: keepPreviousData,
  });

  const emaSlow = useQuery({
    queryKey: ["indicator", "ema_slow", symbol, timeframe, emaSlowPeriod, ...rangeKey],
    queryFn: ({ signal }) =>
      fetchIndicator("ema", symbol, timeframe, { period: emaSlowPeriod }, range, signal),
    staleTime: 30000,
    enabled: activeIndicators.includes("ema") && !!symbol && !!timeframe,
    retry: 1,
    placeholderData: keepPreviousData,
  });

  const rsiPeriod = customParams?.rsi?.period ?? 14;
  const rsi = useQuery({
    queryKey: ["indicator", "rsi", symbol, timeframe, rsiPeriod, ...rangeKey],
    queryFn: ({ signal }) =>
      fetchIndicator("rsi", symbol, timeframe, { period: rsiPeriod }, range, signal),
    staleTime: 30000,
    enabled: activeIndicators.includes("rsi") && !!symbol && !!timeframe,
    retry: 1,
    placeholderData: keepPreviousData,
  });

  const macdFast = customParams?.macd?.fast ?? 12;
  const macdSlow = customParams?.macd?.slow ?? 26;
  const macdSignal = customParams?.macd?.signal ?? 9;
  const macd = useQuery({
    queryKey: ["indicator", "macd", symbol, timeframe, macdFast, macdSlow, macdSignal, ...rangeKey],
    queryFn: ({ signal }) =>
      fetchIndicator(
        "macd",
        symbol,
        timeframe,
        {
          fast: macdFast,
          slow: macdSlow,
          signal: macdSignal,
        },
        range,
        signal,
      ),
    staleTime: 30000,
    enabled: activeIndicators.includes("macd") && !!symbol && !!timeframe,
    retry: 1,
    placeholderData: keepPreviousData,
  });

  const bbPeriod = customParams?.bollinger?.period ?? 20;
  const bbStd = customParams?.bollinger?.std ?? 2;
  const bollinger = useQuery({
    queryKey: ["indicator", "bollinger", symbol, timeframe, bbPeriod, bbStd, ...rangeKey],
    queryFn: ({ signal }) =>
      fetchIndicator(
        "bollinger",
        symbol,
        timeframe,
        { period: bbPeriod, std: bbStd },
        range,
        signal,
      ),
    staleTime: 30000,
    enabled: activeIndicators.includes("bollinger") && !!symbol && !!timeframe,
    retry: 1,
    placeholderData: keepPreviousData,
  });

  const atrPeriod = customParams?.atr?.period ?? 14;
  const atr = useQuery({
    queryKey: ["indicator", "atr", symbol, timeframe, atrPeriod, ...rangeKey],
    queryFn: ({ signal }) =>
      fetchIndicator("atr", symbol, timeframe, { period: atrPeriod }, range, signal),
    staleTime: 30000,
    enabled: activeIndicators.includes("atr") && !!symbol && !!timeframe,
    retry: 1,
    placeholderData: keepPreviousData,
  });

  const donchianPeriod = customParams?.donchian?.period ?? 20;
  const donchian = useQuery({
    queryKey: ["indicator", "donchian", symbol, timeframe, donchianPeriod, ...rangeKey],
    queryFn: ({ signal }) =>
      fetchIndicator("donchian", symbol, timeframe, { period: donchianPeriod }, range, signal),
    staleTime: 30000,
    enabled: activeIndicators.includes("donchian") && !!symbol && !!timeframe,
    retry: 1,
    placeholderData: keepPreviousData,
  });

  const williamsPeriod = customParams?.williams?.period ?? 14;
  const williamsOversold = customParams?.williams?.oversold ?? -80;
  const williamsOverbought = customParams?.williams?.overbought ?? -20;
  const williams = useQuery({
    queryKey: ["indicator", "williams", symbol, timeframe, williamsPeriod, ...rangeKey],
    queryFn: ({ signal }) =>
      fetchIndicator("williams", symbol, timeframe, { period: williamsPeriod }, range, signal),
    staleTime: 0, // Always refetch when period changes
    enabled: activeIndicators.includes("williams") && !!symbol && !!timeframe,
    retry: 1,
    placeholderData: keepPreviousData,
  });

  // OBV doesn't require parameters
  const obv = useQuery({
    queryKey: ["indicator", "obv", symbol, timeframe, ...rangeKey],
    queryFn: ({ signal }) => fetchIndicator("obv", symbol, timeframe, undefined, range, signal),
    staleTime: 30000,
    enabled: activeIndicators.includes("obv") && !!symbol && !!timeframe,
    retry: 1,
    placeholderData: keepPreviousData,
  });

  // Build the data map
  const data: Partial<Record<IndicatorType, IndicatorDataPoint[] | undefined>> = {};

  if (smaFast.data && smaSlow.data) {
    const minLength = Math.min(smaFast.data.length, smaSlow.data.length);
    const merged: IndicatorDataPoint[] = [];
    for (let i = 0; i < minLength; i++) {
      const f = smaFast.data[i];
      const s = smaSlow.data[i];
      merged.push({
        time: f.time,
        value: f.value,
        alt: s?.value,
      });
    }
    data.sma = merged;
  }
  if (emaFast.data && emaSlow.data) {
    // Merge fast/slow EMA into a single array with primary/secondary values
    const minLength = Math.min(emaFast.data.length, emaSlow.data.length);
    const merged: IndicatorDataPoint[] = [];
    for (let i = 0; i < minLength; i++) {
      const f = emaFast.data[i];
      const s = emaSlow.data[i];
      merged.push({
        time: f.time,
        value: f.value,
        alt: s?.value,
      });
    }
    data.ema = merged;
  }
  if (rsi.data) data.rsi = rsi.data;
  if (macd.data) data.macd = macd.data;
  if (bollinger.data) data.bollinger = bollinger.data;
  if (atr.data) data.atr = atr.data;
  if (donchian.data) data.donchian = donchian.data;
  if (williams.data) data.williams = williams.data;
  if (obv.data) data.obv = obv.data;

  return {
    data,
    isLoading:
      smaFast.isLoading ||
      smaSlow.isLoading ||
      emaFast.isLoading ||
      emaSlow.isLoading ||
      rsi.isLoading ||
      macd.isLoading ||
      bollinger.isLoading ||
      atr.isLoading ||
      donchian.isLoading ||
      williams.isLoading ||
      obv.isLoading,
  };
}

export function useIndicatorDataBatch(
  activeIndicators: IndicatorType[],
  symbol: string,
  timeframe: string,
  customParams?: IndicatorCustomParams,
  range?: IndicatorRange,
) {
  const batchEnabled = getFeatureFlag("indicatorBatch");
  const [useFallback, setUseFallback] = useState(!batchEnabled);

  const sortedIndicators = useMemo(() => [...activeIndicators].sort(), [activeIndicators]);

  const smaFastPeriod = customParams?.sma?.fast ?? 10;
  const smaSlowPeriod = customParams?.sma?.slow ?? 20;
  const emaFastPeriod = customParams?.ema?.fast ?? 12;
  const emaSlowPeriod = customParams?.ema?.slow ?? 26;
  const rsiPeriod = customParams?.rsi?.period ?? 14;
  const macdFast = customParams?.macd?.fast ?? 12;
  const macdSlow = customParams?.macd?.slow ?? 26;
  const macdSignal = customParams?.macd?.signal ?? 9;
  const bbPeriod = customParams?.bollinger?.period ?? 20;
  const bbStd = customParams?.bollinger?.std ?? 2;
  const atrPeriod = customParams?.atr?.period ?? 14;
  const donchianPeriod = customParams?.donchian?.period ?? 20;
  const williamsPeriod = customParams?.williams?.period ?? 14;

  const indicators = useMemo(() => {
    const items: BatchIndicatorItem[] = [];
    if (sortedIndicators.includes("ema")) {
      items.push({
        key: "ema_fast",
        type: "ema",
        params: { period: emaFastPeriod },
      });
      items.push({
        key: "ema_slow",
        type: "ema",
        params: { period: emaSlowPeriod },
      });
    }
    if (sortedIndicators.includes("sma")) {
      items.push({
        key: "sma_fast",
        type: "sma",
        params: { period: smaFastPeriod },
      });
      items.push({
        key: "sma_slow",
        type: "sma",
        params: { period: smaSlowPeriod },
      });
    }
    if (sortedIndicators.includes("rsi")) {
      items.push({ key: "rsi", type: "rsi", params: { period: rsiPeriod } });
    }
    if (sortedIndicators.includes("macd")) {
      items.push({
        key: "macd",
        type: "macd",
        params: { fast: macdFast, slow: macdSlow, signal: macdSignal },
      });
    }
    if (sortedIndicators.includes("bollinger")) {
      items.push({
        key: "bollinger",
        type: "bollinger",
        params: { period: bbPeriod, std: bbStd },
      });
    }
    if (sortedIndicators.includes("atr")) {
      items.push({ key: "atr", type: "atr", params: { period: atrPeriod } });
    }
    if (sortedIndicators.includes("donchian")) {
      items.push({
        key: "donchian",
        type: "donchian",
        params: { period: donchianPeriod },
      });
    }
    if (sortedIndicators.includes("williams")) {
      items.push({
        key: "williams",
        type: "williams",
        params: { period: williamsPeriod },
      });
    }
    if (sortedIndicators.includes("obv")) {
      items.push({ key: "obv", type: "obv" });
    }
    return items;
  }, [
    sortedIndicators,
    smaFastPeriod,
    smaSlowPeriod,
    emaFastPeriod,
    emaSlowPeriod,
    rsiPeriod,
    macdFast,
    macdSlow,
    macdSignal,
    bbPeriod,
    bbStd,
    atrPeriod,
    donchianPeriod,
    williamsPeriod,
  ]);

  const paramsKey = useMemo(
    () => ({
      smaFastPeriod,
      smaSlowPeriod,
      emaFastPeriod,
      emaSlowPeriod,
      rsiPeriod,
      macdFast,
      macdSlow,
      macdSignal,
      bbPeriod,
      bbStd,
      atrPeriod,
      donchianPeriod,
      williamsPeriod,
    }),
    [
      smaFastPeriod,
      smaSlowPeriod,
      emaFastPeriod,
      emaSlowPeriod,
      rsiPeriod,
      macdFast,
      macdSlow,
      macdSignal,
      bbPeriod,
      bbStd,
      atrPeriod,
      donchianPeriod,
      williamsPeriod,
    ],
  );

  const batchQuery = useQuery({
    queryKey: [
      "indicatorBatch",
      symbol,
      timeframe,
      range?.from ?? null,
      range?.to ?? null,
      sortedIndicators.join(","),
      paramsKey,
    ],
    queryFn: ({ signal }) => fetchIndicatorBatch(symbol, timeframe, indicators, range, signal),
    enabled: batchEnabled && !useFallback && indicators.length > 0 && !!symbol && !!timeframe,
    staleTime: 30000,
    retry: 1,
  });

  useEffect(() => {
    if (batchQuery.isError) {
      setUseFallback(true);
    }
  }, [batchQuery.isError]);

  useEffect(() => {
    if (!batchEnabled) {
      setUseFallback(true);
      return;
    }
    if (useFallback) {
      setUseFallback(false);
    }
  }, [batchEnabled, symbol, timeframe]);

  useEffect(() => {
    if ((batchQuery.data?.errors?.length ?? 0) > 0) {
      setUseFallback(true);
    }
  }, [batchQuery.data?.errors?.length]);

  const fallback = useIndicatorData(
    useFallback ? activeIndicators : [],
    symbol,
    timeframe,
    customParams,
    range,
  );

  const data = useMemo(() => {
    if (useFallback) {
      return fallback.data;
    }
    const batchData = batchQuery.data?.data ?? {};
    const result: Partial<Record<IndicatorType, IndicatorDataPoint[] | undefined>> = {};

    if (batchData.rsi) result.rsi = batchData.rsi;
    if (batchData.macd) result.macd = batchData.macd;
    if (batchData.bollinger) result.bollinger = batchData.bollinger;
    if (batchData.atr) result.atr = batchData.atr;
    if (batchData.donchian) result.donchian = batchData.donchian;
    if (batchData.williams) result.williams = batchData.williams;
    if (batchData.obv) result.obv = batchData.obv;
    const smaFast = batchData.sma_fast;
    const smaSlow = batchData.sma_slow;
    if (smaFast && smaSlow) {
      const minLength = Math.min(smaFast.length, smaSlow.length);
      const merged: IndicatorDataPoint[] = [];
      for (let i = 0; i < minLength; i++) {
        const f = smaFast[i];
        const s = smaSlow[i];
        merged.push({
          time: f.time,
          value: f.value,
          alt: s?.value,
        });
      }
      result.sma = merged;
    }

    const emaFast = batchData.ema_fast;
    const emaSlow = batchData.ema_slow;
    if (emaFast && emaSlow) {
      const minLength = Math.min(emaFast.length, emaSlow.length);
      const merged: IndicatorDataPoint[] = [];
      for (let i = 0; i < minLength; i++) {
        const f = emaFast[i];
        const s = emaSlow[i];
        merged.push({
          time: f.time,
          value: f.value,
          alt: s?.value,
        });
      }
      result.ema = merged;
    }

    return result;
  }, [batchQuery.data, fallback.data, useFallback]);

  return {
    data,
    isLoading: useFallback ? fallback.isLoading : batchQuery.isLoading,
    isFallback: useFallback,
    errors: batchQuery.data?.errors ?? [],
  };
}
