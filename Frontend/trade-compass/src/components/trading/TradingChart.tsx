import { useEffect } from "react";
import type { IndicatorType } from "@/types/trading";
import type { IndicatorDataPoint } from "@/types/indicators";
import { Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { logger } from "@/lib/logger";

import type { TradingChartProps } from "./chartTypes";
import { ChartOhlcPanel } from "./ChartOhlcPanel";
import { IndicatorSubChartPanels } from "./IndicatorSubChartPanels";
import { useChartRefs } from "./useChartRefs";
import { useChartCreation } from "./useChartCreation";
import { useChartDataSync } from "./useChartDataSync";
import { useChartIndicatorData } from "./useChartIndicatorData";
import { useChartOverlays } from "./useChartOverlays";
import { useChartLazyLoad } from "./useChartLazyLoad";

export function TradingChart({
  data,
  trades,
  swingLevels,
  isLoading,
  chartType = "candlestick",
  activeIndicators = [],
  indicatorData = {} as Partial<Record<IndicatorType, IndicatorDataPoint[] | undefined>>,
  supportOffset = 0,
  resistanceOffset = 0,
  symbol,
  assetClass,
  rsiParams = { period: 14, overbought: 70, oversold: 30 },
  macdParams = { fast: 12, slow: 26, signal: 9 },
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  bollingerParams = { period: 20, std: 2 },
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  emaParams = { fast: 12, slow: 26 },
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  donchianParams = { period: 20 },
  williamsParams = { period: 14, oversold: -80, overbought: -20 },
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  obvParams = {},
  atrParams = { period: 14 },
  onLoadMoreData,
  isLoadingMore = false,
  hasReachedEnd = false,
  initialVisibleRange,
  onVisibleRangeChange,
  compact = false,
  className,
}: TradingChartProps) {
  // -------- centralized refs + derived state --------
  const refs = useChartRefs({
    data,
    trades,
    swingLevels,
    activeIndicators,
    assetClass,
    supportOffset,
    resistanceOffset,
    onLoadMoreData,
    hasReachedEnd,
    isLoadingMore,
    onVisibleRangeChange,
  });

  // -------- mount / symbol change --------
  useEffect(() => {
    const timer = setTimeout(() => refs.setMounted(true), 50);
    return () => clearTimeout(timer);
  }, []);

  useEffect(() => {
    refs.lastVisibleRangeRef.current = null;
    refs.appliedInitialRangeRef.current = false;
  }, [symbol]);

  useEffect(() => {
    if (
      !refs.chartRef.current ||
      !data.length ||
      !initialVisibleRange ||
      refs.appliedInitialRangeRef.current
    )
      return;
    const from = initialVisibleRange.from;
    const to = initialVisibleRange.to;
    if (!Number.isFinite(from) || !Number.isFinite(to)) return;
    const totalBars = data.length;
    const clampedFrom = Math.max(0, Math.min(from, totalBars - 1));
    const clampedTo = Math.max(clampedFrom + 1, Math.min(to, totalBars));
    try {
      refs.chartRef.current
        .timeScale()
        .setVisibleLogicalRange({ from: clampedFrom, to: clampedTo });
      refs.appliedInitialRangeRef.current = true;
      refs.lastVisibleRangeRef.current = { from: clampedFrom, to: clampedTo };
    } catch (e) {
      logger.warn("[Chart] Failed to apply initial visible range:", e);
    }
  }, [initialVisibleRange, data.length, refs.mounted]);

  // ======== MAIN CHART CREATION (delegated to hook) ========
  useChartCreation({
    mounted: refs.mounted,
    compact,
    chartType,
    priceDecimals: refs.priceDecimals,
    data,
    indicatorData,
    initialVisibleRange,
    rsiParams,
    williamsParams,
    showAtr: refs.showAtr,
    showRsi: refs.showRsi,
    showMacd: refs.showMacd,
    showWilliams: refs.showWilliams,
    showObv: refs.showObv,
    setHoveredCandle: refs.setHoveredCandle,
    containerRef: refs.containerRef,
    chartRef: refs.chartRef,
    seriesRef: refs.seriesRef,
    levelSeriesRef: refs.levelSeriesRef,
    overlaySeriesRef: refs.overlaySeriesRef,
    indicatorRefSeriesRef: refs.indicatorRefSeriesRef,
    lastHoveredPanelRef: refs.lastHoveredPanelRef,
    tradeIndexRef: refs.tradeIndexRef,
    lastVisibleRangeRef: refs.lastVisibleRangeRef,
    isInitializingRef: refs.isInitializingRef,
    isSyncingTimeScaleRef: refs.isSyncingTimeScaleRef,
    lazyLoadDebounceRef: refs.lazyLoadDebounceRef,
    obvDataRef: refs.obvDataRef,
    atrChartRef: refs.atrChartRef,
    rsiChartRef: refs.rsiChartRef,
    macdChartRef: refs.macdChartRef,
    williamsChartRef: refs.williamsChartRef,
    obvChartRef: refs.obvChartRef,
    atrSeriesRef: refs.atrSeriesRef,
    rsiSeriesRef: refs.rsiSeriesRef,
    rsiOverboughtRef: refs.rsiOverboughtRef,
    rsiOversoldRef: refs.rsiOversoldRef,
    williamsSeriesRef: refs.williamsSeriesRef,
    williamsOverboughtRef: refs.williamsOverboughtRef,
    williamsOversoldRef: refs.williamsOversoldRef,
    obvSeriesRef: refs.obvSeriesRef,
    macdHistogramRef: refs.macdHistogramRef,
    macdLineRef: refs.macdLineRef,
    macdSignalRef: refs.macdSignalRef,
    bollingerUpperRef: refs.bollingerUpperRef,
    bollingerMiddleRef: refs.bollingerMiddleRef,
    bollingerLowerRef: refs.bollingerLowerRef,
    donchianUpperRef: refs.donchianUpperRef,
    donchianMiddleRef: refs.donchianMiddleRef,
    donchianLowerRef: refs.donchianLowerRef,
  });

  // -------- Lazy loading --------
  useChartLazyLoad({
    mounted: refs.mounted,
    dataLength: data.length,
    showAtr: refs.showAtr,
    showRsi: refs.showRsi,
    showMacd: refs.showMacd,
    showWilliams: refs.showWilliams,
    showObv: refs.showObv,
    chartRef: refs.chartRef,
    dataRef: refs.dataRef,
    onLoadMoreDataRef: refs.onLoadMoreDataRef,
    hasReachedEndRef: refs.hasReachedEndRef,
    isLoadingMoreRef: refs.isLoadingMoreRef,
    onVisibleRangeChangeRef: refs.onVisibleRangeChangeRef,
    lastVisibleRangeRef: refs.lastVisibleRangeRef,
    lazyLoadDebounceRef: refs.lazyLoadDebounceRef,
    lazyLoadUnsubscribeRef: refs.lazyLoadUnsubscribeRef,
    persistRangeDebounceRef: refs.persistRangeDebounceRef,
    PERSIST_DEBOUNCE_MS: refs.PERSIST_DEBOUNCE_MS,
  });

  // -------- Main chart data + reference series sync --------
  useChartDataSync({
    data,
    chartType,
    priceDecimals: refs.priceDecimals,
    chartRef: refs.chartRef,
    seriesRef: refs.seriesRef,
    indicatorRefSeriesRef: refs.indicatorRefSeriesRef,
  });

  // -------- Indicator data updates (delegated to hook) --------
  useChartIndicatorData({
    data,
    indicatorData,
    containerRef: refs.containerRef,
    showRsi: refs.showRsi,
    showWilliams: refs.showWilliams,
    showObv: refs.showObv,
    showAtr: refs.showAtr,
    showMacd: refs.showMacd,
    rsiParams,
    williamsParams,
    macdParams,
    rsiSeriesRef: refs.rsiSeriesRef,
    rsiOverboughtRef: refs.rsiOverboughtRef,
    rsiOversoldRef: refs.rsiOversoldRef,
    williamsSeriesRef: refs.williamsSeriesRef,
    williamsOverboughtRef: refs.williamsOverboughtRef,
    williamsOversoldRef: refs.williamsOversoldRef,
    obvSeriesRef: refs.obvSeriesRef,
    obvDataRef: refs.obvDataRef,
    atrSeriesRef: refs.atrSeriesRef,
    macdHistogramRef: refs.macdHistogramRef,
    macdLineRef: refs.macdLineRef,
    macdSignalRef: refs.macdSignalRef,
  });

  // -------- Overlays (delegated to hook) --------
  useChartOverlays({
    data,
    trades,
    activeIndicators,
    indicatorData,
    adjustedSwingLevels: refs.adjustedSwingLevels,
    containerRef: refs.containerRef,
    chartRef: refs.chartRef,
    seriesRef: refs.seriesRef,
    overlaySeriesRef: refs.overlaySeriesRef,
    levelSeriesRef: refs.levelSeriesRef,
    bollingerUpperRef: refs.bollingerUpperRef,
    bollingerMiddleRef: refs.bollingerMiddleRef,
    bollingerLowerRef: refs.bollingerLowerRef,
    donchianUpperRef: refs.donchianUpperRef,
    donchianMiddleRef: refs.donchianMiddleRef,
    donchianLowerRef: refs.donchianLowerRef,
    mounted: refs.mounted,
    showAtr: refs.showAtr,
    showRsi: refs.showRsi,
    showMacd: refs.showMacd,
    showWilliams: refs.showWilliams,
    showObv: refs.showObv,
    showBollinger: refs.showBollinger,
    showDonchian: refs.showDonchian,
  });

  // ======== JSX ========
  return (
    <div ref={refs.containerRef} className={cn("relative flex w-full flex-1 flex-col", className)}>
      {isLoading && (
        <div className="absolute inset-0 z-20 flex items-center justify-center rounded-lg bg-background/80 backdrop-blur-[2px]">
          <div className="flex flex-col items-center gap-3">
            <Loader2 className="h-8 w-8 animate-spin text-primary" />
            <span className="font-mono text-sm text-muted-foreground">Loading market data...</span>
          </div>
        </div>
      )}
      <div
        id="main-chart"
        className={cn("relative flex-1 flex-shrink-0", compact ? "min-h-[200px]" : "min-h-[500px]")}
      >
        {isLoadingMore && (
          <div className="pointer-events-none absolute left-2 top-10 z-10 flex items-center gap-2 rounded border border-border/50 bg-card/90 px-3 py-1.5 font-mono text-xs backdrop-blur-sm">
            <Loader2 className="h-3 w-3 animate-spin text-primary" />
            <span className="text-muted-foreground">Loading historical data...</span>
          </div>
        )}
        {hasReachedEnd && data.length > 0 && (
          <div className="pointer-events-none absolute right-2 top-2 z-10 rounded border border-border/50 bg-card/90 px-3 py-1.5 font-mono text-xs text-muted-foreground backdrop-blur-sm">
            No more historical data
          </div>
        )}
        {refs.hoveredCandle && (
          <ChartOhlcPanel
            hoveredCandle={refs.hoveredCandle}
            priceDecimals={refs.priceDecimals}
            chartType={chartType}
          />
        )}
      </div>

      <IndicatorSubChartPanels
        showAtr={refs.showAtr}
        showRsi={refs.showRsi}
        showWilliams={refs.showWilliams}
        showObv={refs.showObv}
        showMacd={refs.showMacd}
        compact={compact}
        atrParams={atrParams}
        rsiParams={rsiParams}
        williamsParams={williamsParams}
        macdParams={macdParams}
      />
    </div>
  );
}
