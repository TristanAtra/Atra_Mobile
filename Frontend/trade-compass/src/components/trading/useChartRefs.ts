// Hook that centralizes all chart-related refs and derived state.
// Extracted from TradingChart.tsx to keep the main component under 300 lines.

import { useEffect, useRef, useState, useMemo } from "react";
import type { IChartApi, ISeriesApi } from "lightweight-charts";
import type { Candle, Trade, SwingLevel, IndicatorType } from "@/types/trading";
import type { IndicatorDataPoint } from "@/types/indicators";
import { getPriceDecimals } from "@/lib/utils";
import { buildChartBarTradeIndex, matchTradeForChartBarFromIndex } from "@/lib/chartTradeMatch";
import { type HoveredCandleInfo, hoveredCandlePanelEqual } from "./chartDataUtils";

interface UseChartRefsParams {
  data: Candle[];
  trades?: Trade[];
  swingLevels?: SwingLevel[];
  activeIndicators: IndicatorType[];
  assetClass?: "forex" | "stock" | "crypto";
  supportOffset: number;
  resistanceOffset: number;
  onLoadMoreData?: (beforeTimestamp: number) => void;
  hasReachedEnd: boolean;
  isLoadingMore: boolean;
  onVisibleRangeChange?: (range: { from: number; to: number }) => void;
}

export function useChartRefs({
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
}: UseChartRefsParams) {
  // -------- DOM / chart instance refs --------
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const lazyLoadDebounceRef = useRef<NodeJS.Timeout | null>(null);
  const lazyLoadUnsubscribeRef = useRef<(() => void) | null>(null);
  const dataRef = useRef<Candle[]>(data);
  const onLoadMoreDataRef = useRef(onLoadMoreData);
  const hasReachedEndRef = useRef(hasReachedEnd);
  const isLoadingMoreRef = useRef(isLoadingMore);
  const onVisibleRangeChangeRef = useRef(onVisibleRangeChange);
  const persistRangeDebounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const PERSIST_DEBOUNCE_MS = 400;

  useEffect(() => {
    dataRef.current = data;
    onLoadMoreDataRef.current = onLoadMoreData;
    hasReachedEndRef.current = hasReachedEnd;
    isLoadingMoreRef.current = isLoadingMore;
    onVisibleRangeChangeRef.current = onVisibleRangeChange;
  }, [data, onLoadMoreData, hasReachedEnd, isLoadingMore, onVisibleRangeChange]);

  // -------- Indicator chart refs --------
  const rsiChartRef = useRef<IChartApi | null>(null);
  const macdChartRef = useRef<IChartApi | null>(null);
  const williamsChartRef = useRef<IChartApi | null>(null);
  const obvChartRef = useRef<IChartApi | null>(null);
  const atrChartRef = useRef<IChartApi | null>(null);

  // -------- Indicator series refs --------
  const rsiSeriesRef = useRef<ISeriesApi<"Line"> | null>(null);
  const rsiOverboughtRef = useRef<ISeriesApi<"Line"> | null>(null);
  const rsiOversoldRef = useRef<ISeriesApi<"Line"> | null>(null);
  const williamsSeriesRef = useRef<ISeriesApi<"Line"> | null>(null);
  const williamsOverboughtRef = useRef<ISeriesApi<"Line"> | null>(null);
  const williamsOversoldRef = useRef<ISeriesApi<"Line"> | null>(null);
  const obvSeriesRef = useRef<ISeriesApi<"Line"> | null>(null);
  const atrSeriesRef = useRef<ISeriesApi<"Line"> | null>(null);
  const macdHistogramRef = useRef<ISeriesApi<"Histogram"> | null>(null);
  const macdLineRef = useRef<ISeriesApi<"Line"> | null>(null);
  const macdSignalRef = useRef<ISeriesApi<"Line"> | null>(null);

  // -------- Main series + overlay refs --------
  const seriesRef = useRef<
    ISeriesApi<"Candlestick"> | ISeriesApi<"Bar"> | ISeriesApi<"Line"> | null
  >(null);
  const levelSeriesRef = useRef<ISeriesApi<"Line">[]>([]);
  const overlaySeriesRef = useRef<ISeriesApi<"Line">[]>([]);
  const bollingerUpperRef = useRef<ISeriesApi<"Line"> | null>(null);
  const bollingerMiddleRef = useRef<ISeriesApi<"Line"> | null>(null);
  const bollingerLowerRef = useRef<ISeriesApi<"Line"> | null>(null);
  const donchianUpperRef = useRef<ISeriesApi<"Line"> | null>(null);
  const donchianMiddleRef = useRef<ISeriesApi<"Line"> | null>(null);
  const donchianLowerRef = useRef<ISeriesApi<"Line"> | null>(null);

  // -------- UI state --------
  const [mounted, setMounted] = useState(false);
  const [hoveredCandle, setHoveredCandle] = useState<HoveredCandleInfo | null>(null);
  const lastHoveredPanelRef = useRef<HoveredCandleInfo | null>(null);

  // -------- Trade index --------
  const tradeIndex = useMemo(() => buildChartBarTradeIndex(trades), [trades]);
  const tradeIndexRef = useRef(tradeIndex);
  tradeIndexRef.current = tradeIndex;

  useEffect(() => {
    setHoveredCandle((prev) => {
      if (!prev) return prev;
      const match = matchTradeForChartBarFromIndex(tradeIndex, prev.time);
      const next: HoveredCandleInfo = {
        ...prev,
        entryPrice: match?.entryOnBar ? match.trade.entry_price : undefined,
        exitPrice: match?.exitOnBar ? match.trade.exit_price : undefined,
        tradeType: match?.trade.type,
      };
      if (hoveredCandlePanelEqual(prev, next)) return prev;
      lastHoveredPanelRef.current = next;
      return next;
    });
  }, [tradeIndex]);

  // -------- Internal tracking refs --------
  const obvDataRef = useRef<IndicatorDataPoint[] | undefined>(undefined);
  const isInitializingRef = useRef(true);
  const lastVisibleRangeRef = useRef<{ from: number; to: number } | null>(null);
  const appliedInitialRangeRef = useRef(false);
  const isSyncingTimeScaleRef = useRef(false);
  const indicatorRefSeriesRef = useRef<Map<string, ISeriesApi<"Line">>>(new Map());

  // -------- Derived values --------
  const priceDecimals = useMemo(() => {
    return getPriceDecimals(data, data.length > 0 ? data[0].close : undefined, assetClass);
  }, [data, assetClass]);

  const showRsi = activeIndicators.includes("rsi");
  const showMacd = activeIndicators.includes("macd");
  const showWilliams = activeIndicators.includes("williams");
  const showObv = activeIndicators.includes("obv");
  const showBollinger = activeIndicators.includes("bollinger");
  const showAtr = activeIndicators.includes("atr");
  const showDonchian = activeIndicators.includes("donchian");

  const adjustedSwingLevels = useMemo(() => {
    if (!swingLevels) return [];
    return swingLevels.map((level) => ({
      ...level,
      price:
        level.type === "support"
          ? level.price * (1 + supportOffset / 100)
          : level.price * (1 + resistanceOffset / 100),
    }));
  }, [swingLevels, supportOffset, resistanceOffset]);

  return {
    // DOM / chart refs
    containerRef,
    chartRef,
    lazyLoadDebounceRef,
    lazyLoadUnsubscribeRef,
    dataRef,
    onLoadMoreDataRef,
    hasReachedEndRef,
    isLoadingMoreRef,
    onVisibleRangeChangeRef,
    persistRangeDebounceRef,
    PERSIST_DEBOUNCE_MS,

    // Indicator chart refs
    rsiChartRef,
    macdChartRef,
    williamsChartRef,
    obvChartRef,
    atrChartRef,

    // Indicator series refs
    rsiSeriesRef,
    rsiOverboughtRef,
    rsiOversoldRef,
    williamsSeriesRef,
    williamsOverboughtRef,
    williamsOversoldRef,
    obvSeriesRef,
    atrSeriesRef,
    macdHistogramRef,
    macdLineRef,
    macdSignalRef,

    // Main series + overlay refs
    seriesRef,
    levelSeriesRef,
    overlaySeriesRef,
    bollingerUpperRef,
    bollingerMiddleRef,
    bollingerLowerRef,
    donchianUpperRef,
    donchianMiddleRef,
    donchianLowerRef,

    // UI state
    mounted,
    setMounted,
    hoveredCandle,
    setHoveredCandle,
    lastHoveredPanelRef,

    // Trade index
    tradeIndexRef,

    // Internal tracking
    obvDataRef,
    isInitializingRef,
    lastVisibleRangeRef,
    appliedInitialRangeRef,
    isSyncingTimeScaleRef,
    indicatorRefSeriesRef,

    // Derived
    priceDecimals,
    showRsi,
    showMacd,
    showWilliams,
    showObv,
    showBollinger,
    showAtr,
    showDonchian,
    adjustedSwingLevels,
  };
}
