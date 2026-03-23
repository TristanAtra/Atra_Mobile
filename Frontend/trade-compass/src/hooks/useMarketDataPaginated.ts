import { useState, useCallback, useMemo, useRef, useEffect } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import type { Candle } from "@/types/trading";
import { authFetch } from "@/lib/authFetch";
import { logger } from "@/lib/logger";

/**
 * Fetch initial market data (latest data).
 * Uses optional AbortSignal (e.g. from TanStack Query) so the request is aborted when the query is cancelled (e.g. symbol change).
 */
async function fetchMarketData(
  symbol: string,
  timeframe: string,
  signal?: AbortSignal,
): Promise<Candle[]> {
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
  try {
    const response = await authFetch(`/market-data/${symbol}/${timeframe}`, {
      signal: controller.signal,
    });

    clearTimeout(timeout);

    if (!response.ok) {
      throw new Error(`Failed to fetch market data: ${response.statusText}`);
    }

    const data = await response.json();
    const candles = data.map((candle: any) => ({
      time: candle.time,
      open: candle.open,
      high: candle.high,
      low: candle.low,
      close: candle.close,
      volume: candle.volume,
    }));
    const durationMs = Math.round(performance.now() - start);
    logger.debug("[MarketData Fetch]", {
      symbol,
      timeframe,
      points: candles.length,
      ms: durationMs,
    });
    return candles;
  } catch (error) {
    clearTimeout(timeout);
    throw error;
  }
}

/**
 * Fetch historical data chunk (for pagination).
 * Uses optional AbortSignal so load-more can be aborted when symbol/timeframe changes.
 */
async function fetchHistoricalData(
  symbol: string,
  timeframe: string,
  toTimestamp: number,
  limit: number = 1000,
  signal?: AbortSignal,
): Promise<Candle[]> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 15000);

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
  try {
    const response = await authFetch(
      `/market-data/${symbol}/${timeframe}?to=${toTimestamp}&limit=${limit}`,
      { signal: controller.signal },
    );

    clearTimeout(timeout);

    if (!response.ok) {
      if (response.status === 404) {
        return [];
      }
      throw new Error(`Failed to fetch historical data: ${response.statusText}`);
    }

    const data = await response.json();

    if (!Array.isArray(data) || data.length === 0) {
      return [];
    }

    const candles = data.map((candle: any) => ({
      time: candle.time,
      open: candle.open,
      high: candle.high,
      low: candle.low,
      close: candle.close,
      volume: candle.volume,
    }));
    const durationMs = Math.round(performance.now() - start);
    logger.debug("[MarketData Fetch Historical]", {
      symbol,
      timeframe,
      to: toTimestamp,
      limit,
      points: candles.length,
      ms: durationMs,
    });
    return candles;
  } catch (error) {
    clearTimeout(timeout);
    throw error;
  }
}

/**
 * Merge and deduplicate candle data by timestamp.
 *
 * This function combines existing and new candle data, removing duplicates based on timestamp.
 * If the same timestamp appears in both arrays, the newer data takes precedence.
 * The result is sorted chronologically (oldest to newest).
 *
 * @param existing - Array of existing candles
 * @param newData - Array of new candles to merge
 * @returns Merged and sorted array of unique candles
 *
 * @example
 * const existing = [{ time: 1000, close: 100 }, { time: 2000, close: 200 }];
 * const newData = [{ time: 2000, close: 201 }, { time: 3000, close: 300 }];
 * // Returns: [{ time: 1000, close: 100 }, { time: 2000, close: 201 }, { time: 3000, close: 300 }]
 */
export function mergeAndDeduplicate(existing: Candle[], newData: Candle[]): Candle[] {
  if (newData.length === 0) return existing;
  if (existing.length === 0) return newData;

  // Create a map of existing candles by timestamp
  const candleMap = new Map<number, Candle>();

  // Add existing candles
  for (const candle of existing) {
    candleMap.set(candle.time, candle);
  }

  // Add/update with new candles (newer data takes precedence)
  for (const candle of newData) {
    candleMap.set(candle.time, candle);
  }

  // Convert back to array and sort by timestamp (oldest to newest)
  const merged = Array.from(candleMap.values()).sort((a, b) => a.time - b.time);

  return merged;
}

/**
 * Track loaded timestamp ranges to prevent duplicate API calls
 */
interface LoadedRange {
  from: number; // Oldest timestamp in this range
  to: number; // Newest timestamp in this range
}

/**
 * Check if a requested timestamp range overlaps with already loaded ranges.
 *
 * This prevents duplicate API calls by checking if we've already loaded data
 * that would cover the requested timestamp range.
 *
 * @param beforeTimestamp - The timestamp we're requesting data ending before
 * @param ranges - Array of already loaded timestamp ranges
 * @returns True if we've already loaded data covering this timestamp
 *
 * @example
 * // If we've loaded data from 1000 to 2000, and request data ending before 1500,
 * // this returns true because we already have data covering that range
 */
function hasOverlappingRange(beforeTimestamp: number, ranges: LoadedRange[]): boolean {
  // TEMPORARILY DISABLED: This check was too aggressive and blocking valid fetches.
  // The merge function will handle duplicates, so we can safely fetch even if we have some overlap.
  // TODO: Re-enable with better logic that checks if we have ENOUGH older data, not just ANY older data.

  // For now, always return false to allow fetches. The merge function will deduplicate.
  return false;

  // Original logic (disabled):
  // If we're requesting data ending before 'beforeTimestamp', we want data with timestamps < beforeTimestamp.
  // We should only skip if we have a range that starts significantly before beforeTimestamp.
  // const ONE_DAY_SECONDS = 86400;
  // const hasSignificantOverlap = ranges.some(range => range.from < (beforeTimestamp - ONE_DAY_SECONDS));
  // return hasSignificantOverlap;
}

/**
 * Merge overlapping or adjacent timestamp ranges into consolidated ranges.
 *
 * This optimizes range tracking by combining ranges that overlap or are adjacent,
 * reducing memory usage and improving lookup performance.
 *
 * @param ranges - Array of timestamp ranges (may contain overlaps)
 * @returns Array of merged, non-overlapping ranges
 *
 * @example
 * // Input: [{ from: 1000, to: 2000 }, { from: 1500, to: 3000 }]
 * // Output: [{ from: 1000, to: 3000 }]
 */
export function mergeRanges(ranges: LoadedRange[]): LoadedRange[] {
  if (ranges.length === 0) return [];

  // Sort by 'from' timestamp
  const sorted = [...ranges].sort((a, b) => a.from - b.from);
  const merged: LoadedRange[] = [];

  for (const range of sorted) {
    if (merged.length === 0) {
      merged.push(range);
      continue;
    }

    const last = merged[merged.length - 1];

    // If ranges overlap or are adjacent, merge them
    if (range.from <= last.to) {
      last.to = Math.max(last.to, range.to);
    } else {
      merged.push(range);
    }
  }

  return merged;
}

/**
 * Hook for paginated market data with lazy loading support.
 *
 * Features:
 * - Fetches initial data (latest 60 days by default)
 * - Supports lazy loading of historical data as user scrolls back
 * - Automatically merges and deduplicates data
 * - Tracks loaded ranges to prevent duplicate API calls
 * - Invalidates indicator queries when new data is loaded
 *
 * @param symbol - Trading symbol (e.g., 'USDJPY', 'AAPL')
 * @param timeframe - Timeframe string (e.g., '1 hour', '15 min')
 * @returns Object containing merged data, loading states, and loadMoreData function
 */
export function useMarketDataPaginated(symbol: string, timeframe: string, enabled: boolean = true) {
  const queryClient = useQueryClient();

  // Track loaded timestamp ranges to prevent duplicate fetches
  const loadedRangesRef = useRef<LoadedRange[]>([]);
  const invalidateTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  // AbortController for load-more: aborted when symbol/timeframe changes so in-flight historical fetch is cancelled
  const loadMoreAbortRef = useRef(new AbortController());
  // Track previous symbol/timeframe to distinguish refetch (same sym/tf) from symbol/timeframe change
  const prevSymbolRef = useRef<string>(symbol);
  const prevTimeframeRef = useRef<string>(timeframe);

  // Track if we've reached the end of available data
  const [hasReachedEnd, setHasReachedEnd] = useState(false);

  // Track loading state for additional data
  const [isLoadingMore, setIsLoadingMore] = useState(false);

  // Track any error during pagination
  const [loadError, setLoadError] = useState<Error | null>(null);

  // Fetch initial data using existing hook pattern
  const {
    data: initialData,
    isLoading: isLoadingInitial,
    isError: isInitialError,
    error: initialError,
  } = useQuery<Candle[], Error>({
    queryKey: ["marketData", symbol, timeframe],
    queryFn: ({ signal }) => fetchMarketData(symbol, timeframe, signal),
    staleTime: 30000,
    refetchInterval: 60000, // Refetch every 60s so UI picks up backend tail refresh (historical_data)
    refetchOnWindowFocus: true, // Refetch when user returns to tab
    enabled: enabled && !!symbol && !!timeframe,
    retry: 2,
  });

  // State for merged data (initial + loaded historical chunks)
  const [mergedData, setMergedData] = useState<Candle[]>([]);

  const scheduleInvalidations = useCallback(() => {
    if (invalidateTimerRef.current) {
      clearTimeout(invalidateTimerRef.current);
    }
    invalidateTimerRef.current = setTimeout(() => {
      queryClient.invalidateQueries({
        queryKey: ["indicator"],
        exact: false,
        refetchType: "active",
      });
      queryClient.invalidateQueries({
        queryKey: ["indicatorBatch"],
        exact: false,
        refetchType: "active",
      });
      queryClient.invalidateQueries({
        queryKey: ["sma"],
        exact: false,
        refetchType: "active",
      });
      queryClient.invalidateQueries({
        queryKey: ["swingLevels"],
        exact: false,
        refetchType: "active",
      });
    }, 300);
  }, [queryClient]);

  useEffect(() => {
    return () => {
      if (invalidateTimerRef.current) {
        clearTimeout(invalidateTimerRef.current);
      }
    };
  }, []);

  // Update merged data when initial data changes (symbol/timeframe change or refetch)
  useEffect(() => {
    if (initialData && initialData.length === 0) {
      setMergedData([]);
      loadedRangesRef.current = [];
      return;
    }
    if (!initialData || initialData.length === 0) return;

    const symbolChanged = prevSymbolRef.current !== symbol;
    const timeframeChanged = prevTimeframeRef.current !== timeframe;
    const isNewSymbolOrTimeframe = symbolChanged || timeframeChanged;

    if (isNewSymbolOrTimeframe) {
      // Symbol or timeframe changed: replace merged data and reset pagination state
      prevSymbolRef.current = symbol;
      prevTimeframeRef.current = timeframe;
      loadedRangesRef.current = [];
      setHasReachedEnd(false);
      setLoadError(null);
      const sorted = [...initialData].sort((a, b) => a.time - b.time);
      setMergedData(sorted);
      if (sorted.length > 0) {
        loadedRangesRef.current.push({
          from: sorted[0].time,
          to: sorted[sorted.length - 1].time,
        });
      }
    } else {
      // Refetch (same symbol/timeframe): keep older bars from loadMoreData, replace with new initial data
      const minInitialTime = Math.min(...initialData.map((c) => c.time));
      setMergedData((prev) => {
        const olderBars = prev.filter((c) => c.time < minInitialTime);
        if (olderBars.length > 0) {
          return mergeAndDeduplicate(olderBars, initialData);
        }
        return [...initialData].sort((a, b) => a.time - b.time);
      });
      // First load (no ranges yet): record initial range for overlap tracking
      if (loadedRangesRef.current.length === 0 && initialData.length > 0) {
        const sorted = [...initialData].sort((a, b) => a.time - b.time);
        loadedRangesRef.current.push({
          from: sorted[0].time,
          to: sorted[sorted.length - 1].time,
        });
      }
    }
  }, [initialData, symbol, timeframe]);

  // When symbol or timeframe changes, abort any in-flight load-more so the new symbol's load-more uses a fresh controller
  useEffect(() => {
    loadMoreAbortRef.current.abort();
    loadMoreAbortRef.current = new AbortController();
  }, [symbol, timeframe]);

  /**
   * Load more historical data ending before the specified timestamp.
   *
   * This function is called automatically when the user scrolls to older data in the chart.
   * It fetches historical data chunks and merges them with existing data.
   *
   * @param beforeTimestamp - Unix timestamp in seconds - fetch data ending before this time
   * @param limit - Maximum number of bars to fetch (default: 1000, max: 50000)
   *
   * @example
   * // Load 1000 bars ending before a specific timestamp
   * loadMoreData(1704067200); // Unix timestamp
   */
  const loadMoreData = useCallback(
    async (beforeTimestamp: number, limit: number = 1000) => {
      logger.log("[Lazy Load] loadMoreData called with:", {
        beforeTimestamp,
        limit,
        isLoadingMore,
        hasReachedEnd,
        symbol,
        timeframe,
      });

      // Prevent loading if already loading, reached end, or no symbol/timeframe
      if (isLoadingMore) {
        logger.log("[Lazy Load] ⚠️ Already loading, skipping");
        return;
      }
      if (hasReachedEnd) {
        logger.log("[Lazy Load] ⚠️ Reached end of data, skipping");
        return;
      }
      if (!symbol || !timeframe) {
        logger.log("[Lazy Load] ⚠️ Missing symbol or timeframe, skipping");
        return;
      }

      // Validate limit
      if (limit < 1 || limit > 50000) {
        logger.warn(`Invalid limit ${limit}, using default 1000`);
        limit = 1000;
      }

      // Check if we've already loaded data that covers this timestamp
      logger.log(
        "[Lazy Load] Checking overlap. Requested beforeTimestamp:",
        beforeTimestamp,
        "Loaded ranges:",
        JSON.stringify(loadedRangesRef.current),
      );
      const hasOverlap = hasOverlappingRange(beforeTimestamp, loadedRangesRef.current);
      logger.log("[Lazy Load] Overlap check result:", hasOverlap);

      if (hasOverlap) {
        // Already loaded data for this timestamp range - skip to prevent duplicate API calls
        logger.log("[Lazy Load] ⚠️ Skipping - already have data for this range");
        return;
      }

      logger.log("[Lazy Load] ✅ Proceeding with fetch - no overlap detected");
      setIsLoadingMore(true);
      setLoadError(null);

      try {
        logger.log("[Lazy Load] Fetching historical data:", {
          symbol,
          timeframe,
          beforeTimestamp,
          limit,
        });
        const newData = await fetchHistoricalData(
          symbol,
          timeframe,
          beforeTimestamp,
          limit,
          loadMoreAbortRef.current.signal,
        );
        logger.log("[Lazy Load] Received", newData.length, "new bars");

        if (newData.length === 0) {
          // No more data available
          logger.log("[Lazy Load] No more data available, reached end");
          setHasReachedEnd(true);
          setIsLoadingMore(false);
          return;
        }

        // Merge with existing data
        setMergedData((prev) => {
          logger.log("[Lazy Load] Merging data. Previous:", prev.length, "New:", newData.length);
          const merged = mergeAndDeduplicate(prev, newData);
          logger.log("[Lazy Load] Merged total:", merged.length);

          // Update loaded ranges
          if (merged.length > 0) {
            const oldestTime = merged[0].time;
            const newestTime = merged[merged.length - 1].time;

            // Add the new range (will be merged if overlapping)
            loadedRangesRef.current.push({
              from: oldestTime,
              to: newestTime,
            });

            // Merge overlapping ranges
            loadedRangesRef.current = mergeRanges(loadedRangesRef.current);
          }

          return merged;
        });

        // Debounce invalidations to avoid refetching on rapid scroll
        scheduleInvalidations();
      } catch (error) {
        // AbortError = request was cancelled (e.g. user changed symbol) — don't treat as load error
        const isAbort = error instanceof DOMException && error.name === "AbortError";
        if (!isAbort) {
          console.error("Error loading more data:", error);
          const errorMessage = error instanceof Error ? error.message : "Unknown error";
          setLoadError(new Error(errorMessage));
          if (error instanceof Error && error.message.includes("404")) {
            setHasReachedEnd(true);
          }
        }
      } finally {
        setIsLoadingMore(false);
      }
    },
    [symbol, timeframe, isLoadingMore, hasReachedEnd, scheduleInvalidations],
  );

  // Determine the oldest timestamp in current data
  const oldestTimestamp = useMemo(() => {
    if (mergedData.length === 0) return null;
    return mergedData[0].time;
  }, [mergedData]);

  return {
    // Merged data (initial + all loaded historical chunks)
    data: mergedData,

    // Loading states
    isLoading: isLoadingInitial,
    isLoadingMore,
    isError: isInitialError,
    error: initialError || loadError,

    // Pagination controls
    loadMoreData,
    hasReachedEnd,
    oldestTimestamp,

    // Helper: Check if we can load more data
    canLoadMore: !hasReachedEnd && !isLoadingMore && oldestTimestamp !== null,
  };
}
