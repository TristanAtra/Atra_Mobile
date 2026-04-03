// Hook that subscribes to the main chart's visible-range changes and
// triggers `onLoadMoreData` when the user scrolls close to the oldest bar.
// Also persists the visible range to the parent via `onVisibleRangeChange`.
// Extracted from TradingChart.tsx.

import { useEffect, type MutableRefObject } from "react";
import type { IChartApi } from "lightweight-charts";
import type { Candle } from "@/types/trading";
import { logger } from "@/lib/logger";

export interface UseChartLazyLoadParams {
  mounted: boolean;
  dataLength: number;
  showAtr: boolean;
  showRsi: boolean;
  showMacd: boolean;
  showWilliams: boolean;
  showObv: boolean;

  chartRef: MutableRefObject<IChartApi | null>;
  dataRef: MutableRefObject<Candle[]>;
  onLoadMoreDataRef: MutableRefObject<((beforeTimestamp: number) => void) | undefined>;
  hasReachedEndRef: MutableRefObject<boolean>;
  isLoadingMoreRef: MutableRefObject<boolean>;
  onVisibleRangeChangeRef: MutableRefObject<
    ((range: { from: number; to: number }) => void) | undefined
  >;
  lastVisibleRangeRef: MutableRefObject<{ from: number; to: number } | null>;
  lazyLoadDebounceRef: MutableRefObject<ReturnType<typeof setTimeout> | null>;
  lazyLoadUnsubscribeRef: MutableRefObject<(() => void) | null>;
  persistRangeDebounceRef: MutableRefObject<ReturnType<typeof setTimeout> | null>;
  PERSIST_DEBOUNCE_MS: number;
}

/**
 * Sets up and tears down the lazy-loading subscription on the main chart's time scale.
 */
export function useChartLazyLoad({
  mounted,
  dataLength,
  showAtr,
  showRsi,
  showMacd,
  showWilliams,
  showObv,
  chartRef,
  dataRef,
  onLoadMoreDataRef,
  hasReachedEndRef,
  isLoadingMoreRef,
  onVisibleRangeChangeRef,
  lastVisibleRangeRef,
  lazyLoadDebounceRef,
  lazyLoadUnsubscribeRef,
  persistRangeDebounceRef,
  PERSIST_DEBOUNCE_MS,
}: UseChartLazyLoadParams): void {
  useEffect(() => {
    // Wait for chart to be ready and data to be available
    if (!chartRef.current) {
      logger.log("[Lazy Load] Chart not ready yet");
      return;
    }

    if (!onLoadMoreDataRef.current) {
      logger.log("[Lazy Load] onLoadMoreData callback not available");
      return;
    }

    if (dataRef.current.length === 0) {
      logger.log("[Lazy Load] No data available yet");
      return;
    }

    // Clean up previous subscription if it exists
    if (lazyLoadUnsubscribeRef.current) {
      logger.log("[Lazy Load] Cleaning up previous subscription");
      lazyLoadUnsubscribeRef.current();
      lazyLoadUnsubscribeRef.current = null;
    }

    const chart = chartRef.current;
    const LOAD_THRESHOLD = 0.35; // Prefetch when user is within 35% of the oldest data
    const DEBOUNCE_MS = 500; // Wait 500ms after user stops scrolling

    logger.log("[Lazy Load] Setting up subscription, current data length:", dataRef.current.length);

    // Subscribe to visible range changes for lazy loading
    const handleVisibleRangeChange = (timeRange: any) => {
      if (timeRange && typeof timeRange.from === "number" && typeof timeRange.to === "number") {
        const range = { from: timeRange.from, to: timeRange.to };
        lastVisibleRangeRef.current = range;
        // Notify parent for persistence (debounced)
        const cb = onVisibleRangeChangeRef.current;
        if (cb) {
          if (persistRangeDebounceRef.current) clearTimeout(persistRangeDebounceRef.current);
          persistRangeDebounceRef.current = setTimeout(() => {
            persistRangeDebounceRef.current = null;
            cb(range);
          }, PERSIST_DEBOUNCE_MS);
        }
      }
      // Use refs to get current values (not closure values)
      const currentData = dataRef.current;
      const currentOnLoadMore = onLoadMoreDataRef.current;
      const currentHasReachedEnd = hasReachedEndRef.current;
      const currentIsLoadingMore = isLoadingMoreRef.current;

      if (!timeRange || currentHasReachedEnd || currentIsLoadingMore || !currentOnLoadMore) {
        return;
      }

      // Clear existing debounce timer
      if (lazyLoadDebounceRef.current) {
        clearTimeout(lazyLoadDebounceRef.current);
      }

      // Debounce the check to avoid excessive API calls during rapid scrolling
      lazyLoadDebounceRef.current = setTimeout(() => {
        // Double-check chart still exists and data is available
        if (!chartRef.current || currentData.length === 0) return;

        try {
          // Get visible range in logical coordinates (index-based)
          const visibleFromIndex = Math.floor(timeRange.from as number);
          const visibleToIndex = Math.floor(timeRange.to as number);
          const visibleRangeSize = visibleToIndex - visibleFromIndex;

          // Calculate threshold: load when user is within 20% of the start OR within 50 bars
          const percentageThreshold = visibleRangeSize * LOAD_THRESHOLD;
          const fixedThreshold = 80; // Always load when within 80 bars of the start
          const threshold = Math.max(percentageThreshold, fixedThreshold);

          // Debug logging
          logger.log("[Lazy Load] Visible range:", {
            from: visibleFromIndex,
            to: visibleToIndex,
            size: visibleRangeSize,
            threshold,
            totalData: currentData.length,
            shouldLoad: visibleFromIndex < threshold,
            distanceFromStart: visibleFromIndex,
          });

          // Check if user has scrolled close to the oldest data (index 0)
          if (visibleFromIndex < threshold) {
            const oldestCandle = currentData[0];
            if (oldestCandle && oldestCandle.time) {
              const beforeTimestamp = oldestCandle.time - 1;
              logger.log(
                "[Lazy Load] Triggering loadMoreData for timestamp:",
                beforeTimestamp,
                "Current data length:",
                currentData.length,
              );
              currentOnLoadMore(beforeTimestamp);
            }
          }
        } catch (error) {
          logger.warn("Error in lazy loading check:", error);
        }
      }, DEBOUNCE_MS);
    };

    chart.timeScale().subscribeVisibleLogicalRangeChange(handleVisibleRangeChange);

    // Store unsubscribe function for cleanup
    lazyLoadUnsubscribeRef.current = () => {
      chart.timeScale().unsubscribeVisibleLogicalRangeChange(handleVisibleRangeChange);
    };

    return () => {
      if (persistRangeDebounceRef.current) {
        clearTimeout(persistRangeDebounceRef.current);
        persistRangeDebounceRef.current = null;
      }
      // Unsubscribe from visible range changes
      if (lazyLoadUnsubscribeRef.current) {
        try {
          lazyLoadUnsubscribeRef.current();
        } catch (e) {
          logger.warn("[Lazy Load] Error unsubscribing:", e);
        }
        lazyLoadUnsubscribeRef.current = null;
      }
      // Clear debounce timer on cleanup
      if (lazyLoadDebounceRef.current) {
        clearTimeout(lazyLoadDebounceRef.current);
        lazyLoadDebounceRef.current = null;
      }
    };
  }, [
    mounted,
    dataLength,
    showAtr,
    showRsi,
    showMacd,
    showWilliams,
    showObv,
    // Refs are stable across renders but listed to satisfy react-hooks/exhaustive-deps
    PERSIST_DEBOUNCE_MS,
    chartRef,
    dataRef,
    hasReachedEndRef,
    isLoadingMoreRef,
    lastVisibleRangeRef,
    lazyLoadDebounceRef,
    lazyLoadUnsubscribeRef,
    onLoadMoreDataRef,
    onVisibleRangeChangeRef,
    persistRangeDebounceRef,
  ]);
}
