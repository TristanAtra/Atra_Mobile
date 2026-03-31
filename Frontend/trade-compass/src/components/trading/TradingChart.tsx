import { useEffect, useRef, useState, useMemo } from "react";
import {
  createChart,
  ColorType,
  IChartApi,
  ISeriesApi,
  CandlestickData,
  BarData,
  LineStyle,
  LineData,
  LineWidth,
  CrosshairMode,
} from "lightweight-charts";
import type {
  Candle,
  ChartType,
  Trade,
  SwingLevel,
  IndicatorType,
  RsiChartParams,
  MacdChartParams,
  BollingerChartParams,
  EmaChartParams,
  DonchianChartParams,
  WilliamsChartParams,
  ObvChartParams,
} from "@/types/trading";
import type { IndicatorDataPoint } from "@/types/indicators";
import { Loader2 } from "lucide-react";
import { cn, getPriceDecimals } from "@/lib/utils";
import { logger } from "@/lib/logger";
import { toChartTime } from "@/lib/chartTime";
import { buildChartBarTradeIndex, matchTradeForChartBarFromIndex } from "@/lib/chartTradeMatch";
import { isDisplayablePrice } from "@/lib/chartDisplay";

// Type for hovered candle info panel
interface HoveredCandleInfo {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  entryPrice?: number;
  exitPrice?: number;
  tradeType?: "LONG" | "SHORT";
}

function hoveredCandlePanelEqual(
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

interface TradingChartProps {
  data: Candle[];
  trades?: Trade[];
  swingLevels?: SwingLevel[];
  isLoading?: boolean;
  chartType?: ChartType;
  activeIndicators?: IndicatorType[];
  indicatorData?: Partial<Record<IndicatorType, IndicatorDataPoint[] | undefined>>;
  supportOffset?: number;
  resistanceOffset?: number;
  symbol?: string;
  assetClass?: "forex" | "stock" | "crypto";
  rsiParams?: RsiChartParams;
  macdParams?: MacdChartParams;
  bollingerParams?: BollingerChartParams;
  emaParams?: EmaChartParams;
  donchianParams?: DonchianChartParams;
  williamsParams?: WilliamsChartParams;
  obvParams?: ObvChartParams;
  atrParams?: { period: number };
  onLoadMoreData?: (beforeTimestamp: number) => void;
  isLoadingMore?: boolean;
  hasReachedEnd?: boolean;
  initialVisibleRange?: { from: number; to: number } | null;
  onVisibleRangeChange?: (range: { from: number; to: number }) => void;
  /** When true, uses shorter min heights for mobile/tablet viewports */
  compact?: boolean;
  /** Additional CSS classes for the root container */
  className?: string;
}

// Indicator colors
const INDICATOR_COLORS: Record<string, string> = {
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

// Helper function to sort and deduplicate chart data by time
function sortAndDeduplicateData<T extends { time: any }>(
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

function getMaxSeriesPoints(container: HTMLElement | null, multiplier = 2): number {
  const width = container?.clientWidth ?? 800;
  return Math.max(300, Math.floor(width * multiplier));
}

function downsampleLineData<T extends { time: any }>(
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

function prepareLineSeriesData<T extends { time: any }>(
  data: T[],
  getValue: (item: T) => number,
  maxPoints: number,
): T[] {
  const sorted = sortAndDeduplicateData(data, getValue);
  return downsampleLineData(sorted, getValue, maxPoints);
}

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
  bollingerParams = { period: 20, std: 2 },
  emaParams = { fast: 12, slow: 26 },
  donchianParams = { period: 20 },
  williamsParams = { period: 14, oversold: -80, overbought: -20 },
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

  // Keep refs in sync with props
  useEffect(() => {
    dataRef.current = data;
    onLoadMoreDataRef.current = onLoadMoreData;
    hasReachedEndRef.current = hasReachedEnd;
    isLoadingMoreRef.current = isLoadingMore;
    onVisibleRangeChangeRef.current = onVisibleRangeChange;
  }, [data, onLoadMoreData, hasReachedEnd, isLoadingMore, onVisibleRangeChange]);
  const rsiChartRef = useRef<IChartApi | null>(null);
  const macdChartRef = useRef<IChartApi | null>(null);
  const williamsChartRef = useRef<IChartApi | null>(null);
  const obvChartRef = useRef<IChartApi | null>(null);
  const atrChartRef = useRef<IChartApi | null>(null);

  // Sub-chart series refs (so we can update data without recreating charts)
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
  const [mounted, setMounted] = useState(false);
  const [hoveredCandle, setHoveredCandle] = useState<HoveredCandleInfo | null>(null);
  const lastHoveredPanelRef = useRef<HoveredCandleInfo | null>(null);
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
  const obvDataRef = useRef<IndicatorDataPoint[] | undefined>(undefined);
  const isInitializingRef = useRef(true);
  const lastVisibleRangeRef = useRef<{ from: number; to: number } | null>(null);
  const appliedInitialRangeRef = useRef(false);
  // Guard to prevent infinite sync loops between charts
  const isSyncingTimeScaleRef = useRef(false);
  // Reference series on indicator charts to align their time scale with the main chart
  const indicatorRefSeriesRef = useRef<Map<string, ISeriesApi<"Line">>>(new Map());

  // Calculate price decimals for formatting
  const priceDecimals = useMemo(() => {
    return getPriceDecimals(data, data.length > 0 ? data[0].close : undefined, assetClass);
  }, [data, assetClass]);

  // Calculate which sub-charts to show
  const showRsi = activeIndicators.includes("rsi");
  const showMacd = activeIndicators.includes("macd");
  const showWilliams = activeIndicators.includes("williams");
  const showObv = activeIndicators.includes("obv");
  const showBollinger = activeIndicators.includes("bollinger");
  const showAtr = activeIndicators.includes("atr");
  const overlayIndicators = activeIndicators.filter((i) => ["ema", "sma"].includes(i));

  // Adjust swing levels based on offsets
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

  // Trigger mount after initial render
  useEffect(() => {
    const timer = setTimeout(() => setMounted(true), 50);
    return () => clearTimeout(timer);
  }, []);

  // Reset saved visible range when switching symbols
  useEffect(() => {
    lastVisibleRangeRef.current = null;
    appliedInitialRangeRef.current = false;
  }, [symbol]);

  // Apply persisted visible range when it arrives after chart is ready (e.g. after hydration)
  useEffect(() => {
    if (!chartRef.current || !data.length || !initialVisibleRange || appliedInitialRangeRef.current)
      return;
    const from = initialVisibleRange.from;
    const to = initialVisibleRange.to;
    if (!Number.isFinite(from) || !Number.isFinite(to)) return;
    const totalBars = data.length;
    const clampedFrom = Math.max(0, Math.min(from, totalBars - 1));
    const clampedTo = Math.max(clampedFrom + 1, Math.min(to, totalBars));
    try {
      chartRef.current.timeScale().setVisibleLogicalRange({ from: clampedFrom, to: clampedTo });
      appliedInitialRangeRef.current = true;
      lastVisibleRangeRef.current = { from: clampedFrom, to: clampedTo };
    } catch (e) {
      logger.warn("[Chart] Failed to apply initial visible range:", e);
    }
  }, [initialVisibleRange, data.length, mounted]);

  // Create main chart when mounted
  useEffect(() => {
    if (!mounted || !containerRef.current) return;

    // Mark initialization as starting
    isInitializingRef.current = true;

    const container = containerRef.current;
    const mainChartContainer = container.querySelector("#main-chart") as HTMLElement;
    if (!mainChartContainer) return;

    // Calculate main chart height: fill available space, but maintain minimum
    // When no indicators: chart extends to fill space (date axis near Strategy Lab)
    // When indicators present: chart fills remaining space after indicators take their space
    // Use container height and subtract indicator heights if present
    const containerHeight = container.clientHeight || window.innerHeight * 0.6;
    const subH = compact ? 80 : 120;
    const macdH = compact ? 100 : 150;
    const indicatorHeights =
      (showAtr ? subH : 0) +
      (showRsi ? subH : 0) +
      (showMacd ? macdH : 0) +
      (showWilliams ? subH : 0) +
      (showObv ? subH : 0);
    const minMainHeight = compact ? 280 : 500;
    const mainHeight = Math.max(minMainHeight, containerHeight - indicatorHeights);

    // Cleanup previous charts
    if (chartRef.current) chartRef.current.remove();
    if (atrChartRef.current) atrChartRef.current.remove();
    if (rsiChartRef.current) rsiChartRef.current.remove();
    if (macdChartRef.current) macdChartRef.current.remove();
    if (williamsChartRef.current) williamsChartRef.current.remove();
    if (obvChartRef.current) obvChartRef.current.remove();

    // Time scale always shows on main chart
    const mainShowsTimeScale = true;

    const getChartOptions = (showTimeScale: boolean) => ({
      width: container.clientWidth,
      layout: {
        background: { type: ColorType.Solid, color: "#fffcf6" },
        textColor: "#1a1a1a",
        fontFamily: "'JetBrains Mono', monospace",
        attributionLogo: false,
      },
      grid: {
        vertLines: { color: "#f0ebe3" },
        horzLines: { color: "#f0ebe3" },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: {
          color: "#6b7280",
          width: 1 as LineWidth,
          style: LineStyle.Dashed,
          labelBackgroundColor: "#faf7f2",
          labelVisible: showTimeScale,
        },
        horzLine: {
          visible: false, // Disabled: we use a custom DOM-based horizontal crosshair
          labelVisible: false, // that stays visible while the cursor is on the chart
        },
      },
      rightPriceScale: {
        borderColor: "#e5e2dc",
        minimumWidth: 70,
        autoScale: true,
        scaleMargins: {
          top: 0.1,
          bottom: 0.1,
        },
      },
      leftPriceScale: {
        visible: false,
        borderColor: "#e5e2dc",
        minimumWidth: 60,
        autoScale: true,
        scaleMargins: {
          top: 0.8,
          bottom: 0.05,
        },
      },
      timeScale: {
        borderColor: "#e5e2dc",
        timeVisible: true,
        secondsVisible: false,
        visible: showTimeScale,
        rightOffset: 50, // Allow more empty space on the right side (50 bars)
        shiftVisibleRangeOnNewBar: false, // Don't auto-scroll when new bars arrive
      },
      handleScroll: {
        mouseWheel: true,
        pressedMouseMove: true,
        horzTouchDrag: true,
        vertTouchDrag: true,
      },
      handleScale: {
        axisPressedMouseMove: true,
        mouseWheel: true,
        pinch: true,
      },
    });

    // Create main chart
    const chart = createChart(mainChartContainer, {
      ...getChartOptions(mainShowsTimeScale),
      height: mainHeight,
    });

    // Calculate minMove based on price decimals
    const minMove =
      priceDecimals === 6
        ? 0.000001
        : priceDecimals === 5
          ? 0.00001
          : priceDecimals === 4
            ? 0.0001
            : priceDecimals === 3
              ? 0.001
              : 0.01;

    const priceFormatOpts = {
      type: "custom" as const,
      formatter: (price: number) => price.toFixed(priceDecimals),
      minMove: minMove,
    };

    let mainSeries: ISeriesApi<"Candlestick"> | ISeriesApi<"Bar"> | ISeriesApi<"Line">;
    if (chartType === "bar") {
      mainSeries = chart.addBarSeries({
        upColor: "#16a34a",
        downColor: "#dc2626",
        priceFormat: priceFormatOpts,
      });
    } else if (chartType === "line") {
      mainSeries = chart.addLineSeries({
        color: "#6366f1",
        lineWidth: 2 as LineWidth,
        priceFormat: priceFormatOpts,
      });
    } else {
      mainSeries = chart.addCandlestickSeries({
        upColor: "#5cb88d",
        downColor: "#d4826a",
        borderUpColor: "#4da87d",
        borderDownColor: "#c4725a",
        wickUpColor: "#4da87d",
        wickDownColor: "#c4725a",
        priceFormat: priceFormatOpts,
      });
    }

    chartRef.current = chart;
    seriesRef.current = mainSeries;
    levelSeriesRef.current = [];
    overlaySeriesRef.current = [];

    // OHLC panel: `param.time` is chart bar time (see @/lib/chartTime). Trade timestamps must be converted with toChartTime before comparison.
    chart.subscribeCrosshairMove((param) => {
      if (!param.time || !param.point || param.point.x < 0 || param.point.y < 0) {
        if (hoveredCandlePanelEqual(lastHoveredPanelRef.current, null)) return;
        lastHoveredPanelRef.current = null;
        setHoveredCandle(null);
        return;
      }

      const seriesData = param.seriesData.get(mainSeries);
      if (!seriesData) return;

      const chartTime = param.time as number;
      const match = matchTradeForChartBarFromIndex(tradeIndexRef.current, chartTime);

      if ("open" in seriesData) {
        const next: HoveredCandleInfo = {
          time: chartTime,
          open: (seriesData as CandlestickData).open,
          high: (seriesData as CandlestickData).high,
          low: (seriesData as CandlestickData).low,
          close: (seriesData as CandlestickData).close,
          entryPrice: match?.entryOnBar ? match.trade.entry_price : undefined,
          exitPrice: match?.exitOnBar ? match.trade.exit_price : undefined,
          tradeType: match?.trade.type,
        };
        if (hoveredCandlePanelEqual(lastHoveredPanelRef.current, next)) return;
        lastHoveredPanelRef.current = next;
        setHoveredCandle(next);
      } else if ("value" in seriesData) {
        const price = (seriesData as LineData).value;
        const next: HoveredCandleInfo = {
          time: chartTime,
          open: price,
          high: price,
          low: price,
          close: price,
          entryPrice: match?.entryOnBar ? match.trade.entry_price : undefined,
          exitPrice: match?.exitOnBar ? match.trade.exit_price : undefined,
          tradeType: match?.trade.type,
        };
        if (hoveredCandlePanelEqual(lastHoveredPanelRef.current, next)) return;
        lastHoveredPanelRef.current = next;
        setHoveredCandle(next);
      }
    });

    // Set initial data
    if (data.length > 0) {
      if (chartType === "line") {
        const lineChartData: LineData[] = data.map((c) => ({
          time: toChartTime(c.time) as any,
          value: c.close,
        }));
        const sortedLineData = sortAndDeduplicateData(lineChartData, (d) => d.value);
        (mainSeries as ISeriesApi<"Line">).setData(sortedLineData);
      } else {
        const ohlcData: CandlestickData[] = data.map((c) => ({
          time: toChartTime(c.time) as any,
          open: c.open,
          high: c.high,
          low: c.low,
          close: c.close,
        }));
        const sortedChartData = sortAndDeduplicateData(ohlcData, (d) => d.close);
        (mainSeries as ISeriesApi<"Candlestick">).setData(sortedChartData);
      }
      // Prefer persisted range (e.g. from tab restore), then in-session ref, else show latest
      const persistedRange =
        initialVisibleRange &&
        Number.isFinite(initialVisibleRange.from) &&
        Number.isFinite(initialVisibleRange.to)
          ? initialVisibleRange
          : null;
      const savedRange = persistedRange ?? lastVisibleRangeRef.current;
      if (savedRange && Number.isFinite(savedRange.from) && Number.isFinite(savedRange.to)) {
        const totalBars = data.length;
        const from = Math.max(0, Math.min(savedRange.from, totalBars - 1));
        const to = Math.max(from + 1, Math.min(savedRange.to, totalBars));
        try {
          chart.timeScale().setVisibleLogicalRange({ from, to });
        } catch (e) {
          logger.warn("[Chart Init] Failed to restore range, using latest candles:", e);
          showLatestCandles(chart, data, 200);
        }
      } else {
        showLatestCandles(chart, data, 200);
      }
    }

    // Helper: add an invisible reference series to an indicator chart so it shares
    // the same time-point count as the main chart.  This ensures logical-range sync
    // keeps all charts vertically aligned AND preserves whitespace when panning.
    const refData = data.map((c) => ({ time: toChartTime(c.time) as any }));
    const addReferenceTimeSeries = (indicatorChart: IChartApi, key: string) => {
      const refSeries = indicatorChart.addLineSeries({
        lastValueVisible: false,
        priceLineVisible: false,
        crosshairMarkerVisible: false,
        color: "transparent",
      });
      refSeries.setData(refData);
      indicatorRefSeriesRef.current.set(key, refSeries);
    };

    // Create ATR sub-chart
    if (showAtr) {
      const atrContainer = container.querySelector("#atr-chart") as HTMLElement;
      if (atrContainer) {
        const atrChart = createChart(atrContainer, {
          ...getChartOptions(false),
          height: subH,
        });

        // Add ATR line
        const atrSeries = atrChart.addLineSeries({
          color: INDICATOR_COLORS.atr,
          lineWidth: 2,
          priceLineVisible: false,
        });

        // Keep refs so later effects can update without recreating charts
        atrSeriesRef.current = atrSeries;
        addReferenceTimeSeries(atrChart, "atr");

        // Set ATR scale
        atrChart.priceScale("right").applyOptions({
          scaleMargins: { top: 0.1, bottom: 0.1 },
        });

        // Set data if available
        const atrData = indicatorData.atr;
        if (atrData && atrData.length > 0) {
          const lineData: LineData[] = atrData
            .filter((d) => d.value !== undefined)
            .map((d) => ({ time: toChartTime(d.time) as any, value: d.value! }));
          const maxPoints = getMaxSeriesPoints(containerRef.current);
          const preparedLineData = prepareLineSeriesData(lineData, (d) => d.value, maxPoints);
          atrSeries.setData(preparedLineData);
        }

        atrChartRef.current = atrChart;

        // Sync crosshair between main chart and ATR
        chart.subscribeCrosshairMove((param) => {
          if (param.time && atrSeries && atrChart) {
            try {
              atrChart.setCrosshairPosition(NaN, param.time, atrSeries);
            } catch (e) {
              // Silently handle errors during initialization
            }
          } else {
            atrChart?.clearCrosshairPosition();
          }
        });
        atrChart.subscribeCrosshairMove((param) => {
          if (param.time && mainSeries && chart) {
            try {
              chart.setCrosshairPosition(NaN, param.time, mainSeries);
            } catch (e) {
              // Silently handle errors during initialization
            }
          } else {
            chart?.clearCrosshairPosition();
          }
        });

        // Bidirectional time scale sync: ATR -> main chart
        atrChart.timeScale().subscribeVisibleLogicalRangeChange((logicalRange) => {
          if (logicalRange && chart && !isSyncingTimeScaleRef.current) {
            isSyncingTimeScaleRef.current = true;
            chart.timeScale().setVisibleLogicalRange(logicalRange);
            isSyncingTimeScaleRef.current = false;
          }
        });
      }
    }

    // Create RSI sub-chart
    if (showRsi) {
      const rsiContainer = container.querySelector("#rsi-chart") as HTMLElement;
      if (rsiContainer) {
        const rsiChart = createChart(rsiContainer, {
          ...getChartOptions(false),
          height: subH,
        });

        // Add RSI line
        const rsiSeries = rsiChart.addLineSeries({
          color: INDICATOR_COLORS.rsi,
          lineWidth: 2,
          priceLineVisible: false,
        });

        // Add reference lines at custom overbought/oversold levels
        const rsiOversold = rsiChart.addLineSeries({
          color: "rgba(239, 68, 68, 0.5)",
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          priceLineVisible: false,
          lastValueVisible: false,
        });
        const rsiOverbought = rsiChart.addLineSeries({
          color: "rgba(34, 197, 94, 0.5)",
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          priceLineVisible: false,
          lastValueVisible: false,
        });

        // Keep refs so later effects can update without recreating charts
        rsiSeriesRef.current = rsiSeries;
        rsiOversoldRef.current = rsiOversold;
        rsiOverboughtRef.current = rsiOverbought;
        addReferenceTimeSeries(rsiChart, "rsi");

        // Set RSI scale
        rsiChart.priceScale("right").applyOptions({
          scaleMargins: { top: 0.1, bottom: 0.1 },
        });

        // Set data if available
        const rsiData = indicatorData.rsi;
        if (rsiData && rsiData.length > 0) {
          const lineData: LineData[] = rsiData
            .filter((d) => d.value !== undefined)
            .map((d) => ({ time: toChartTime(d.time) as any, value: d.value! }));
          const maxPoints = getMaxSeriesPoints(containerRef.current);
          const preparedLineData = prepareLineSeriesData(lineData, (d) => d.value, maxPoints);
          rsiSeries.setData(preparedLineData);

          // Reference lines spanning the data at custom levels
          if (data.length > 0) {
            const minTime = toChartTime(data[0].time);
            const maxTime = toChartTime(data[data.length - 1].time);
            // Reference lines are always sorted (minTime < maxTime)
            rsiOversold.setData([
              { time: minTime as any, value: rsiParams.oversold },
              { time: maxTime as any, value: rsiParams.oversold },
            ]);
            rsiOverbought.setData([
              { time: minTime as any, value: rsiParams.overbought },
              { time: maxTime as any, value: rsiParams.overbought },
            ]);
          }
        }

        rsiChartRef.current = rsiChart;

        // Sync crosshair between main chart and RSI
        chart.subscribeCrosshairMove((param) => {
          if (param.time) {
            rsiChart.setCrosshairPosition(NaN, param.time, rsiSeries);
          } else {
            rsiChart.clearCrosshairPosition();
          }
        });
        rsiChart.subscribeCrosshairMove((param) => {
          if (param.time && mainSeries) {
            chart.setCrosshairPosition(NaN, param.time, mainSeries);
          } else {
            chart.clearCrosshairPosition();
          }
        });

        // Bidirectional time scale sync: RSI -> main chart
        rsiChart.timeScale().subscribeVisibleLogicalRangeChange((logicalRange) => {
          if (logicalRange && chart && !isSyncingTimeScaleRef.current) {
            isSyncingTimeScaleRef.current = true;
            chart.timeScale().setVisibleLogicalRange(logicalRange);
            isSyncingTimeScaleRef.current = false;
          }
        });
      }
    }

    // Create Williams %R sub-chart
    if (showWilliams) {
      const williamsContainer = container.querySelector("#williams-chart") as HTMLElement;
      if (williamsContainer) {
        const williamsChart = createChart(williamsContainer, {
          ...getChartOptions(false),
          height: subH,
        });

        // Add Williams %R line
        const williamsSeries = williamsChart.addLineSeries({
          color: INDICATOR_COLORS.williams,
          lineWidth: 2,
          priceLineVisible: false,
        });

        // Add reference lines at custom overbought/oversold levels
        const williamsOversold = williamsChart.addLineSeries({
          color: "rgba(239, 68, 68, 0.5)",
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          priceLineVisible: false,
          lastValueVisible: false,
        });
        const williamsOverbought = williamsChart.addLineSeries({
          color: "rgba(34, 197, 94, 0.5)",
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          priceLineVisible: false,
          lastValueVisible: false,
        });

        // Keep refs so later effects can update without recreating charts
        williamsSeriesRef.current = williamsSeries;
        williamsOversoldRef.current = williamsOversold;
        williamsOverboughtRef.current = williamsOverbought;
        addReferenceTimeSeries(williamsChart, "williams");

        // Set Williams %R scale (ranges from -100 to 0)
        williamsChart.priceScale("right").applyOptions({
          scaleMargins: { top: 0.1, bottom: 0.1 },
        });

        // Set data if available
        const williamsData = indicatorData.williams;
        if (williamsData && williamsData.length > 0) {
          const lineData: LineData[] = williamsData
            .filter((d) => d.value !== undefined)
            .map((d) => ({ time: toChartTime(d.time) as any, value: d.value! }));
          const maxPoints = getMaxSeriesPoints(containerRef.current);
          const preparedLineData = prepareLineSeriesData(lineData, (d) => d.value, maxPoints);
          williamsSeries.setData(preparedLineData);

          // Reference lines spanning the data at custom levels
          if (data.length > 0) {
            const minTime = toChartTime(data[0].time);
            const maxTime = toChartTime(data[data.length - 1].time);
            // Reference lines are always sorted (minTime < maxTime)
            williamsOversold.setData([
              { time: minTime as any, value: williamsParams.oversold },
              { time: maxTime as any, value: williamsParams.oversold },
            ]);
            williamsOverbought.setData([
              { time: minTime as any, value: williamsParams.overbought },
              { time: maxTime as any, value: williamsParams.overbought },
            ]);
          }
        }

        williamsChartRef.current = williamsChart;

        // Sync crosshair between main chart and Williams %R
        chart.subscribeCrosshairMove((param) => {
          if (param.time) {
            williamsChart.setCrosshairPosition(NaN, param.time, williamsSeries);
          } else {
            williamsChart.clearCrosshairPosition();
          }
        });
        williamsChart.subscribeCrosshairMove((param) => {
          if (param.time && mainSeries) {
            chart.setCrosshairPosition(NaN, param.time, mainSeries);
          } else {
            chart.clearCrosshairPosition();
          }
        });

        // Bidirectional time scale sync: Williams -> main chart
        williamsChart.timeScale().subscribeVisibleLogicalRangeChange((logicalRange) => {
          if (logicalRange && chart && !isSyncingTimeScaleRef.current) {
            isSyncingTimeScaleRef.current = true;
            chart.timeScale().setVisibleLogicalRange(logicalRange);
            isSyncingTimeScaleRef.current = false;
          }
        });
      }
    }

    // Create OBV sub-chart
    if (showObv) {
      const obvContainer = container.querySelector("#obv-chart") as HTMLElement;
      if (obvContainer) {
        const obvChart = createChart(obvContainer, {
          ...getChartOptions(false),
          height: subH,
        });

        // Add OBV line with custom price formatter (K units, no decimals)
        const obvSeries = obvChart.addLineSeries({
          color: INDICATOR_COLORS.obv,
          lineWidth: 2,
          priceLineVisible: false,
          priceFormat: {
            type: "custom",
            formatter: (price: number) => {
              if (price >= 1000) {
                return `${Math.round(price / 1000)}K`;
              }
              return Math.round(price).toString();
            },
            minMove: 1,
          },
        });

        // Keep refs so later effects can update without recreating charts
        obvSeriesRef.current = obvSeries;
        addReferenceTimeSeries(obvChart, "obv");

        // Set OBV scale (cumulative values can be large)
        obvChart.priceScale("right").applyOptions({
          scaleMargins: { top: 0.1, bottom: 0.1 },
        });

        // Set data if available
        const obvData = indicatorData.obv;
        if (obvData && obvData.length > 0) {
          const lineData: LineData[] = obvData
            .filter((d) => d.value !== undefined)
            .map((d) => ({ time: toChartTime(d.time) as any, value: d.value! }));
          const maxPoints = getMaxSeriesPoints(containerRef.current);
          const preparedLineData = prepareLineSeriesData(lineData, (d) => d.value, maxPoints);
          obvSeries.setData(preparedLineData);
        }

        obvChartRef.current = obvChart;

        // Sync crosshair between main chart and OBV
        // Update OBV data ref for crosshair alignment
        obvDataRef.current = indicatorData.obv;

        chart.subscribeCrosshairMove((param) => {
          if (param.time && obvSeries) {
            try {
              // Find exact or nearest OBV data point to ensure proper alignment
              let targetTime: any = param.time;
              const currentObvData = obvDataRef.current;
              if (currentObvData && currentObvData.length > 0) {
                // Try to find exact match first
                const exactMatch = currentObvData.find((d) => d.time === param.time);
                if (!exactMatch) {
                  // Find nearest OBV point to ensure crosshair aligns with data
                  const times = currentObvData.map((d) => d.time as number);
                  const paramTimeNum = param.time as number;
                  let nearestIdx = 0;
                  let minDiff = Math.abs(times[0] - paramTimeNum);
                  for (let i = 1; i < times.length; i++) {
                    const diff = Math.abs(times[i] - paramTimeNum);
                    if (diff < minDiff) {
                      minDiff = diff;
                      nearestIdx = i;
                    }
                  }
                  targetTime = currentObvData[nearestIdx].time as any;
                } else {
                  targetTime = exactMatch.time as any;
                }
              }
              obvChart.setCrosshairPosition(NaN, targetTime, obvSeries);
            } catch (e) {
              // If exact timestamp fails, try to find nearest point
              // lightweight-charts should handle this, but add error handling
              logger.warn("OBV crosshair sync error:", e);
            }
          } else {
            obvChart.clearCrosshairPosition();
          }
        });
        obvChart.subscribeCrosshairMove((param) => {
          if (param.time && mainSeries) {
            try {
              chart.setCrosshairPosition(NaN, param.time, mainSeries);
            } catch (e) {
              logger.warn("Main chart crosshair sync error:", e);
            }
          } else {
            chart.clearCrosshairPosition();
          }
        });

        // Bidirectional time scale sync: OBV -> main chart
        obvChart.timeScale().subscribeVisibleLogicalRangeChange((logicalRange) => {
          if (logicalRange && chart && !isSyncingTimeScaleRef.current) {
            isSyncingTimeScaleRef.current = true;
            chart.timeScale().setVisibleLogicalRange(logicalRange);
            isSyncingTimeScaleRef.current = false;
          }
        });
      }
    }

    // Create MACD sub-chart
    if (showMacd) {
      const macdContainer = container.querySelector("#macd-chart") as HTMLElement;
      if (macdContainer) {
        const macdChart = createChart(macdContainer, {
          ...getChartOptions(false),
          height: macdH,
        });

        // Add histogram
        const histogramSeries = macdChart.addHistogramSeries({
          color: INDICATOR_COLORS.histogram_positive,
          priceLineVisible: false,
        });

        // Add MACD and Signal lines
        const macdLineSeries = macdChart.addLineSeries({
          color: INDICATOR_COLORS.macd,
          lineWidth: 2,
          priceLineVisible: false,
        });
        const signalSeries = macdChart.addLineSeries({
          color: INDICATOR_COLORS.signal,
          lineWidth: 2,
          priceLineVisible: false,
        });

        // Keep refs so later effects can update without recreating charts
        macdHistogramRef.current = histogramSeries;
        macdLineRef.current = macdLineSeries;
        macdSignalRef.current = signalSeries;
        addReferenceTimeSeries(macdChart, "macd");

        // Set data if available
        const macdData = indicatorData.macd;
        if (macdData && macdData.length > 0) {
          const histData = macdData
            .filter((d) => d.histogram !== undefined)
            .map((d) => ({
              time: toChartTime(d.time) as any,
              value: d.histogram!,
              color:
                d.histogram! >= 0
                  ? INDICATOR_COLORS.histogram_positive
                  : INDICATOR_COLORS.histogram_negative,
            }));
          const maxPoints = getMaxSeriesPoints(containerRef.current);
          const preparedHistData = prepareLineSeriesData(histData, (d) => d.value, maxPoints);
          histogramSeries.setData(preparedHistData);

          const macdLineData = macdData
            .filter((d) => d.macd !== undefined)
            .map((d) => ({ time: toChartTime(d.time) as any, value: d.macd! }));
          const preparedMacdLineData = prepareLineSeriesData(
            macdLineData,
            (d) => d.value,
            maxPoints,
          );
          macdLineSeries.setData(preparedMacdLineData);

          const signalData = macdData
            .filter((d) => d.signal !== undefined)
            .map((d) => ({ time: toChartTime(d.time) as any, value: d.signal! }));
          const preparedSignalData = prepareLineSeriesData(signalData, (d) => d.value, maxPoints);
          signalSeries.setData(preparedSignalData);
        }

        macdChartRef.current = macdChart;

        // Sync crosshair between main chart and MACD
        chart.subscribeCrosshairMove((param) => {
          if (param.time && histogramSeries && macdChart) {
            try {
              macdChart.setCrosshairPosition(NaN, param.time, histogramSeries);
            } catch (e) {
              // Silently handle errors during initialization
            }
          } else {
            macdChart?.clearCrosshairPosition();
          }
        });
        macdChart.subscribeCrosshairMove((param) => {
          if (param.time && mainSeries && chart) {
            try {
              chart.setCrosshairPosition(NaN, param.time, mainSeries);
            } catch (e) {
              // Silently handle errors during initialization
            }
          } else {
            chart?.clearCrosshairPosition();
          }
        });

        // Also sync RSI and MACD if both are active
        if (rsiChartRef.current && rsiSeriesRef.current) {
          const rsiChart = rsiChartRef.current;
          const rsiSeries = rsiSeriesRef.current;

          macdChart.subscribeCrosshairMove((param) => {
            if (param.time && rsiSeries && rsiChart) {
              try {
                rsiChart.setCrosshairPosition(NaN, param.time, rsiSeries);
              } catch (e) {
                // Silently handle errors during initialization
              }
            } else {
              rsiChart?.clearCrosshairPosition();
            }
          });
          rsiChart.subscribeCrosshairMove((param) => {
            if (param.time && histogramSeries && macdChart) {
              try {
                macdChart.setCrosshairPosition(NaN, param.time, histogramSeries);
              } catch (e) {
                // Silently handle errors during initialization
              }
            } else {
              macdChart?.clearCrosshairPosition();
            }
          });
        }

        // Bidirectional time scale sync: MACD -> main chart
        macdChart.timeScale().subscribeVisibleLogicalRangeChange((logicalRange) => {
          if (logicalRange && chart && !isSyncingTimeScaleRef.current) {
            isSyncingTimeScaleRef.current = true;
            chart.timeScale().setVisibleLogicalRange(logicalRange);
            isSyncingTimeScaleRef.current = false;
          }
        });
      }
    }

    // Sync time scales via logical range.  All indicator charts now share the same
    // time-point count as the main chart (via invisible reference series), so
    // logical-range sync gives correct vertical alignment AND preserves whitespace.
    chart.timeScale().subscribeVisibleLogicalRangeChange((logicalRange) => {
      if (logicalRange && !isSyncingTimeScaleRef.current) {
        isSyncingTimeScaleRef.current = true;
        atrChartRef.current?.timeScale().setVisibleLogicalRange(logicalRange);
        rsiChartRef.current?.timeScale().setVisibleLogicalRange(logicalRange);
        williamsChartRef.current?.timeScale().setVisibleLogicalRange(logicalRange);
        obvChartRef.current?.timeScale().setVisibleLogicalRange(logicalRange);
        macdChartRef.current?.timeScale().setVisibleLogicalRange(logicalRange);
        isSyncingTimeScaleRef.current = false;
      }
    });

    // Sync all time scales after chart creation to ensure alignment (logical range)
    setTimeout(() => {
      if (data.length > 0) {
        showLatestCandles(chart, data, 200);
        const logicalRange = chart.timeScale().getVisibleLogicalRange();
        if (logicalRange) {
          atrChartRef.current?.timeScale().setVisibleLogicalRange(logicalRange);
          rsiChartRef.current?.timeScale().setVisibleLogicalRange(logicalRange);
          macdChartRef.current?.timeScale().setVisibleLogicalRange(logicalRange);
          williamsChartRef.current?.timeScale().setVisibleLogicalRange(logicalRange);
          obvChartRef.current?.timeScale().setVisibleLogicalRange(logicalRange);
        }
        // Mark initialization complete after view is set
        isInitializingRef.current = false;
      }
    }, 100); // Increased delay to ensure all sub-charts are ready

    // Lazy loading subscription will be set up in a separate effect after chart is created

    // Resize handler - always size charts from their actual DOM containers
    const handleResize = () => {
      if (!containerRef.current) return;

      const width = containerRef.current.clientWidth;
      const mainEl = containerRef.current.querySelector("#main-chart") as HTMLElement | null;
      const atrEl = containerRef.current.querySelector("#atr-chart") as HTMLElement | null;
      const rsiEl = containerRef.current.querySelector("#rsi-chart") as HTMLElement | null;
      const macdEl = containerRef.current.querySelector("#macd-chart") as HTMLElement | null;
      const williamsEl = containerRef.current.querySelector(
        "#williams-chart",
      ) as HTMLElement | null;
      const obvEl = containerRef.current.querySelector("#obv-chart") as HTMLElement | null;

      // Calculate main chart height: use actual measured height of flex container
      let mainHeight = mainEl?.clientHeight || 0;
      // If height is too small (flex layout not applied yet), calculate from container
      if (mainHeight < 100) {
        const containerHeight = containerRef.current.clientHeight || window.innerHeight * 0.6;
        const resizeSubH = compact ? 80 : 120;
        const resizeMacdH = compact ? 100 : 150;
        const indicatorHeights =
          (showAtr ? resizeSubH : 0) +
          (showRsi ? resizeSubH : 0) +
          (showMacd ? resizeMacdH : 0) +
          (showWilliams ? resizeSubH : 0) +
          (showObv ? resizeSubH : 0);
        mainHeight = Math.max(minMainHeight, containerHeight - indicatorHeights);
      }
      mainHeight = Math.max(minMainHeight, mainHeight);
      const atrHeight = atrEl?.clientHeight || 0;
      const rsiHeight = rsiEl?.clientHeight || 0;
      const macdHeight = macdEl?.clientHeight || 0;
      const williamsHeight = williamsEl?.clientHeight || 0;
      const obvHeight = obvEl?.clientHeight || 0;

      chartRef.current?.applyOptions({ width, height: mainHeight });
      if (atrChartRef.current && atrHeight > 0) {
        atrChartRef.current.applyOptions({ width, height: atrHeight });
      }
      if (rsiChartRef.current && rsiHeight > 0) {
        rsiChartRef.current.applyOptions({ width, height: rsiHeight });
      }
      if (macdChartRef.current && macdHeight > 0) {
        macdChartRef.current.applyOptions({ width, height: macdHeight });
      }
      if (williamsChartRef.current && williamsHeight > 0) {
        williamsChartRef.current.applyOptions({ width, height: williamsHeight });
      }
      if (obvChartRef.current && obvHeight > 0) {
        obvChartRef.current.applyOptions({ width, height: obvHeight });
      }
    };

    // Resize when our container changes size (Strategy Lab toggle / viewport)
    const resizeObserver = new ResizeObserver(() => {
      requestAnimationFrame(handleResize);
    });
    resizeObserver.observe(container);

    const parentEl = container.parentElement;
    if (parentEl) resizeObserver.observe(parentEl);

    window.addEventListener("resize", handleResize);

    // Initial + post-layout resize
    handleResize();
    const rafId = requestAnimationFrame(handleResize);

    // Custom DOM-based horizontal crosshair line + price label.
    // The built-in horzLine in lightweight-charts v4 Normal mode fades when the
    // cursor stops moving.  Instead we render our own HTML overlay which is
    // rock-steady and follows the cursor's exact Y position.
    const horzLineEl = document.createElement("div");
    horzLineEl.style.cssText = [
      "position:absolute",
      "left:0",
      "right:70px",
      "height:0",
      "border-top:1px dashed #6b7280",
      "pointer-events:none",
      "display:none",
      "z-index:4",
    ].join(";");
    mainChartContainer.appendChild(horzLineEl);

    const priceLabelEl = document.createElement("div");
    priceLabelEl.style.cssText = [
      "position:absolute",
      "right:0",
      "width:69px",
      "transform:translateY(-50%)",
      "background:#faf7f2",
      "color:#1a1a1a",
      "font-family:'JetBrains Mono',monospace",
      "font-size:11px",
      "padding:2px 4px",
      "text-align:center",
      "border:1px solid #e5e2dc",
      "border-radius:2px",
      "pointer-events:none",
      "display:none",
      "z-index:5",
    ].join(";");
    mainChartContainer.appendChild(priceLabelEl);

    const updateCrosshairPosition = (y: number) => {
      horzLineEl.style.top = `${y}px`;
      horzLineEl.style.display = "block";

      try {
        const price = mainSeries.coordinateToPrice(y);
        if (price !== null && Number.isFinite(price as number)) {
          priceLabelEl.textContent = (price as number).toFixed(priceDecimals);
          priceLabelEl.style.top = `${y}px`;
          priceLabelEl.style.display = "block";
        } else {
          priceLabelEl.style.display = "none";
        }
      } catch {
        priceLabelEl.style.display = "none";
      }
    };

    const hideCrosshair = () => {
      horzLineEl.style.display = "none";
      priceLabelEl.style.display = "none";
    };

    const onChartMouseMove = (e: MouseEvent) => {
      const rect = mainChartContainer.getBoundingClientRect();
      updateCrosshairPosition(e.clientY - rect.top);
    };

    const onChartTouchMove = (e: TouchEvent) => {
      if (e.touches.length !== 1) return;
      const rect = mainChartContainer.getBoundingClientRect();
      updateCrosshairPosition(e.touches[0].clientY - rect.top);
    };

    mainChartContainer.addEventListener("mousemove", onChartMouseMove);
    mainChartContainer.addEventListener("mouseleave", hideCrosshair);
    mainChartContainer.addEventListener("touchmove", onChartTouchMove, { passive: true });
    mainChartContainer.addEventListener("touchend", hideCrosshair);

    return () => {
      mainChartContainer.removeEventListener("mousemove", onChartMouseMove);
      mainChartContainer.removeEventListener("mouseleave", hideCrosshair);
      mainChartContainer.removeEventListener("touchmove", onChartTouchMove);
      mainChartContainer.removeEventListener("touchend", hideCrosshair);
      horzLineEl.remove();
      priceLabelEl.remove();
      cancelAnimationFrame(rafId);
      resizeObserver.disconnect();
      window.removeEventListener("resize", handleResize);

      // Clear lazy load debounce timer
      if (lazyLoadDebounceRef.current) {
        clearTimeout(lazyLoadDebounceRef.current);
        lazyLoadDebounceRef.current = null;
      }
      // Note: time range subscriptions are cleaned up when chart is removed

      chartRef.current?.remove();
      atrChartRef.current?.remove();
      rsiChartRef.current?.remove();
      macdChartRef.current?.remove();
      williamsChartRef.current?.remove();
      obvChartRef.current?.remove();
      chartRef.current = null;
      atrChartRef.current = null;
      rsiChartRef.current = null;
      macdChartRef.current = null;
      williamsChartRef.current = null;
      obvChartRef.current = null;

      atrSeriesRef.current = null;
      rsiSeriesRef.current = null;
      rsiOverboughtRef.current = null;
      rsiOversoldRef.current = null;
      williamsSeriesRef.current = null;
      williamsOverboughtRef.current = null;
      williamsOversoldRef.current = null;
      obvSeriesRef.current = null;
      macdHistogramRef.current = null;
      macdLineRef.current = null;
      macdSignalRef.current = null;

      seriesRef.current = null;
      levelSeriesRef.current = [];
      overlaySeriesRef.current = [];
      indicatorRefSeriesRef.current.clear();

      // Reset initialization flag on cleanup
      isInitializingRef.current = true;
    };
  }, [
    mounted,
    chartType,
    compact,
    showAtr,
    showRsi,
    showMacd,
    showWilliams,
    showObv,
    rsiParams.overbought,
    rsiParams.oversold,
    williamsParams.oversold,
    williamsParams.overbought,
  ]);

  // Helper function to calculate latest week range
  const getLatestWeekRange = (candles: Candle[]): { from: number; to: number } | null => {
    if (candles.length === 0) return null;
    const latestTime = candles[candles.length - 1].time;
    const weekAgo = latestTime - 7 * 24 * 60 * 60; // 7 days in seconds
    return { from: weekAgo, to: latestTime };
  };

  // Helper function to show latest N candlesticks
  const showLatestCandles = (chart: IChartApi, candles: Candle[], count: number = 200) => {
    if (!chart || candles.length === 0) return;

    const totalCandles = candles.length;
    const startIndex = Math.max(0, totalCandles - count);

    try {
      chart.timeScale().setVisibleLogicalRange({
        from: startIndex,
        to: totalCandles - 1,
      });
      // Scroll to position latest candle at the right edge
      chart.timeScale().scrollToRealTime();
    } catch (e) {
      logger.warn("Failed to set visible logical range, using fitContent:", e);
      chart.timeScale().fitContent();
      // Even if fitContent is used, try to scroll to real time
      try {
        chart.timeScale().scrollToRealTime();
      } catch (scrollError) {
        logger.warn("Failed to scroll to real time:", scrollError);
      }
    }
  };

  // Set up lazy loading subscription after chart is created and data is available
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

    logger.log(
      "[Lazy Load] ✅ Setting up subscription, current data length:",
      dataRef.current.length,
    );

    // Subscribe to visible range changes for lazy loading
    // lightweight-charts subscribeVisibleLogicalRangeChange returns an unsubscribe function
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
          // Use the larger of: 20% of visible range, or 50 bars (for better UX when zoomed out)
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
          // Trigger if visible start is within threshold of index 0
          if (visibleFromIndex < threshold) {
            // Get the oldest timestamp in current data
            const oldestCandle = currentData[0];
            if (oldestCandle && oldestCandle.time) {
              // Request data ending before the oldest candle so the backend returns strictly older data (or hits the API when the store has nothing older)
              const beforeTimestamp = oldestCandle.time - 1;
              logger.log(
                "[Lazy Load] ✅ Triggering loadMoreData for timestamp:",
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
  }, [mounted, data.length, showAtr, showRsi, showMacd, showWilliams, showObv]); // Re-setup when chart is mounted, data length changes, or indicators change

  // Update main chart data when data changes (including when new historical data is loaded)
  useEffect(() => {
    if (!seriesRef.current || !chartRef.current || data.length === 0) return;

    const minMove =
      priceDecimals === 6
        ? 0.000001
        : priceDecimals === 5
          ? 0.00001
          : priceDecimals === 4
            ? 0.0001
            : priceDecimals === 3
              ? 0.001
              : 0.01;
    const priceFormatUpdate = {
      type: "custom" as const,
      formatter: (price: number) => price.toFixed(priceDecimals),
      minMove: minMove,
    };

    if (chartType === "line") {
      const lineChartData: LineData[] = data.map((c) => ({
        time: toChartTime(c.time) as any,
        value: c.close,
      }));
      const sortedLineData = sortAndDeduplicateData(lineChartData, (d) => d.value);
      logger.log("[Chart Update] Setting", sortedLineData.length, "line points to chart");
      (seriesRef.current as ISeriesApi<"Line">).setData(sortedLineData);
    } else {
      const chartData: CandlestickData[] = data.map((c) => ({
        time: toChartTime(c.time) as any,
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
      }));
      const sortedChartData = sortAndDeduplicateData(chartData, (d) => d.close);
      logger.log("[Chart Update] Setting", sortedChartData.length, "candles to chart");
      (seriesRef.current as ISeriesApi<"Candlestick">).setData(sortedChartData);
    }

    seriesRef.current.applyOptions({ priceFormat: priceFormatUpdate });

    // Don't auto-scroll when new historical data is loaded (preserve user's view)
    if (data.length > 0 && chartRef.current) {
      const visibleRange = chartRef.current.timeScale().getVisibleLogicalRange();
      if (visibleRange) {
        const visibleTo = visibleRange.to as number;
        const totalBars = data.length;
        if (visibleTo >= totalBars - 50) {
          showLatestCandles(chartRef.current, data, 200);
        }
      }
    }
  }, [data, priceDecimals, chartType]);

  // Update reference series on indicator charts when candle data changes (e.g. lazy loading)
  useEffect(() => {
    if (data.length === 0 || indicatorRefSeriesRef.current.size === 0) return;
    const refData = data.map((c) => ({ time: toChartTime(c.time) as any }));
    indicatorRefSeriesRef.current.forEach((series) => {
      try {
        series.setData(refData);
      } catch {
        // Ignore if chart/series was already removed
      }
    });
  }, [data]);

  // Update RSI sub-chart series when data/params change
  useEffect(() => {
    if (!showRsi) return;

    const rsiSeries = rsiSeriesRef.current;
    const rsiOversold = rsiOversoldRef.current;
    const rsiOverbought = rsiOverboughtRef.current;
    if (!rsiSeries || !rsiOversold || !rsiOverbought) return;

    const rsiData = indicatorData.rsi;
    if (rsiData && rsiData.length > 0) {
      const lineData: LineData[] = rsiData
        .filter((d) => d.value !== undefined)
        .map((d) => ({ time: toChartTime(d.time) as any, value: d.value! }));
      const maxPoints = getMaxSeriesPoints(containerRef.current);
      const preparedLineData = prepareLineSeriesData(lineData, (d) => d.value, maxPoints);
      rsiSeries.setData(preparedLineData);
    } else {
      rsiSeries.setData([]);
    }

    // Reference lines spanning the visible candle window
    if (data.length > 0) {
      const minTime = toChartTime(data[0].time);
      const maxTime = toChartTime(data[data.length - 1].time);
      // Reference lines are always sorted (minTime < maxTime)
      rsiOversold.setData([
        { time: minTime as any, value: rsiParams.oversold },
        { time: maxTime as any, value: rsiParams.oversold },
      ]);
      rsiOverbought.setData([
        { time: minTime as any, value: rsiParams.overbought },
        { time: maxTime as any, value: rsiParams.overbought },
      ]);
    }
  }, [
    showRsi,
    indicatorData.rsi,
    data,
    rsiParams.period,
    rsiParams.overbought,
    rsiParams.oversold,
  ]);

  // Update Williams %R sub-chart series when data/params change
  useEffect(() => {
    if (!showWilliams) return;

    const williamsSeries = williamsSeriesRef.current;
    const williamsOversold = williamsOversoldRef.current;
    const williamsOverbought = williamsOverboughtRef.current;
    if (!williamsSeries || !williamsOversold || !williamsOverbought) return;

    const williamsData = indicatorData.williams;
    if (williamsData && williamsData.length > 0) {
      const lineData: LineData[] = williamsData
        .filter((d) => d.value !== undefined)
        .map((d) => ({ time: toChartTime(d.time) as any, value: d.value! }));
      const maxPoints = getMaxSeriesPoints(containerRef.current);
      const preparedLineData = prepareLineSeriesData(lineData, (d) => d.value, maxPoints);
      williamsSeries.setData(preparedLineData);
    } else {
      // Clear data if no data available
      williamsSeries.setData([]);
    }

    // Always update reference lines when params change
    if (data.length > 0) {
      const minTime = toChartTime(data[0].time);
      const maxTime = toChartTime(data[data.length - 1].time);
      // Reference lines are always sorted (minTime < maxTime)
      williamsOversold.setData([
        { time: minTime as any, value: williamsParams.oversold },
        { time: maxTime as any, value: williamsParams.oversold },
      ]);
      williamsOverbought.setData([
        { time: minTime as any, value: williamsParams.overbought },
        { time: maxTime as any, value: williamsParams.overbought },
      ]);
    }
  }, [
    showWilliams,
    indicatorData.williams,
    data,
    williamsParams.period,
    williamsParams.oversold,
    williamsParams.overbought,
  ]);

  // Update OBV sub-chart series when data changes
  useEffect(() => {
    if (!showObv) return;

    const obvSeries = obvSeriesRef.current;
    if (!obvSeries) return;

    const obvData = indicatorData.obv;
    // Update OBV data ref for crosshair sync
    obvDataRef.current = obvData;
    if (obvData && obvData.length > 0) {
      let lineData: LineData[] = obvData
        .filter((d) => d.value !== undefined)
        .map((d) => ({ time: toChartTime(d.time) as any, value: d.value! }));

      // Check if OBV data is missing the latest candle
      // If candle data has more recent timestamps than OBV data, extend OBV line
      if (data.length > 0 && lineData.length > 0) {
        const latestCandleTime = toChartTime(data[data.length - 1].time);
        const latestObvTime = lineData[lineData.length - 1].time as number;

        // Check if latest candle timestamp already exists in OBV data
        const candleTimeNum =
          typeof latestCandleTime === "number" ? latestCandleTime : Number(latestCandleTime);
        const timeExists = lineData.some((d) => {
          const dTime = typeof d.time === "number" ? d.time : Number(d.time);
          return dTime === candleTimeNum;
        });

        // If latest candle is newer than latest OBV and doesn't exist, extend OBV line
        // Use the last OBV value to maintain continuity
        if (!timeExists && latestCandleTime > latestObvTime) {
          const lastObvValue = lineData[lineData.length - 1].value;
          lineData.push({
            time: latestCandleTime as any,
            value: lastObvValue,
          });
        }
      }

      const maxPoints = getMaxSeriesPoints(containerRef.current);
      const preparedLineData = prepareLineSeriesData(lineData, (d) => d.value, maxPoints);
      obvSeries.setData(preparedLineData);
    } else {
      // Clear data if no data available
      obvSeries.setData([]);
    }
  }, [showObv, indicatorData.obv, data]);

  // Update ATR sub-chart series when data changes
  useEffect(() => {
    if (!showAtr) return;

    const atrSeries = atrSeriesRef.current;
    if (!atrSeries) return;

    const atrData = indicatorData.atr;
    if (atrData && atrData.length > 0) {
      const lineData: LineData[] = atrData
        .filter((d) => d.value !== undefined)
        .map((d) => ({ time: toChartTime(d.time) as any, value: d.value! }));
      const maxPoints = getMaxSeriesPoints(containerRef.current);
      const preparedLineData = prepareLineSeriesData(lineData, (d) => d.value, maxPoints);
      atrSeries.setData(preparedLineData);
    } else {
      // Clear data if no data available
      atrSeries.setData([]);
    }
  }, [showAtr, indicatorData.atr, data]);

  // Update MACD sub-chart series when data/params change
  useEffect(() => {
    if (!showMacd) return;

    const histogramSeries = macdHistogramRef.current;
    const macdLineSeries = macdLineRef.current;
    const signalSeries = macdSignalRef.current;
    if (!histogramSeries || !macdLineSeries || !signalSeries) return;

    const macdData = indicatorData.macd;
    if (macdData && macdData.length > 0) {
      const histData = macdData
        .filter((d) => d.histogram !== undefined)
        .map((d) => ({
          time: toChartTime(d.time) as any,
          value: d.histogram!,
          color:
            d.histogram! >= 0
              ? INDICATOR_COLORS.histogram_positive
              : INDICATOR_COLORS.histogram_negative,
        }));
      const maxPoints = getMaxSeriesPoints(containerRef.current);
      const preparedHistData = prepareLineSeriesData(histData, (d) => d.value, maxPoints);
      histogramSeries.setData(preparedHistData);

      const macdLineData = macdData
        .filter((d) => d.macd !== undefined)
        .map((d) => ({ time: toChartTime(d.time) as any, value: d.macd! }));
      const preparedMacdLineData = prepareLineSeriesData(macdLineData, (d) => d.value, maxPoints);
      macdLineSeries.setData(preparedMacdLineData);

      const signalData = macdData
        .filter((d) => d.signal !== undefined)
        .map((d) => ({ time: toChartTime(d.time) as any, value: d.signal! }));
      const preparedSignalData = prepareLineSeriesData(signalData, (d) => d.value, maxPoints);
      signalSeries.setData(preparedSignalData);
    } else {
      histogramSeries.setData([]);
      macdLineSeries.setData([]);
      signalSeries.setData([]);
    }
  }, [showMacd, indicatorData.macd, macdParams.fast, macdParams.slow, macdParams.signal]);

  // Render overlay indicators (EMA crossover, ATR) on main chart
  useEffect(() => {
    if (!chartRef.current || !data.length) return;

    // Remove existing overlay series
    overlaySeriesRef.current.forEach((series) => {
      try {
        chartRef.current?.removeSeries(series);
      } catch {
        // Series might already be removed
      }
    });
    overlaySeriesRef.current = [];

    overlayIndicators.forEach((indicator) => {
      const indData = indicatorData[indicator];
      if (!indData || indData.length === 0) return;

      if (indicator === "ema") {
        // EMA crossover: render fast and slow lines using value/alt from IndicatorDataPoint
        const fastSeries = chartRef.current!.addLineSeries({
          color: INDICATOR_COLORS.ema_fast,
          lineWidth: 2,
          priceLineVisible: false,
          lastValueVisible: true,
          crosshairMarkerVisible: false,
        });

        const slowSeries = chartRef.current!.addLineSeries({
          color: INDICATOR_COLORS.ema_slow,
          lineWidth: 2,
          priceLineVisible: false,
          lastValueVisible: true,
          crosshairMarkerVisible: false,
        });

        const fastData: LineData[] = indData
          .filter((d) => d.value !== undefined)
          .map((d) => ({ time: toChartTime(d.time) as any, value: d.value! }));

        const slowData: LineData[] = indData
          .filter((d) => d.alt !== undefined)
          .map((d) => ({ time: toChartTime(d.time) as any, value: d.alt! }));

        const maxPoints = getMaxSeriesPoints(containerRef.current);
        const preparedFastData = prepareLineSeriesData(fastData, (d) => d.value, maxPoints);
        const preparedSlowData = prepareLineSeriesData(slowData, (d) => d.value, maxPoints);
        fastSeries.setData(preparedFastData);
        slowSeries.setData(preparedSlowData);

        overlaySeriesRef.current.push(fastSeries, slowSeries);
      } else if (indicator === "sma") {
        // SMA crossover: render fast and slow lines using value/alt from IndicatorDataPoint
        const fastSeries = chartRef.current!.addLineSeries({
          color: INDICATOR_COLORS.sma_fast,
          lineWidth: 2,
          priceLineVisible: false,
          lastValueVisible: true,
          crosshairMarkerVisible: false,
        });

        const slowSeries = chartRef.current!.addLineSeries({
          color: INDICATOR_COLORS.sma_slow,
          lineWidth: 2,
          priceLineVisible: false,
          lastValueVisible: true,
          crosshairMarkerVisible: false,
        });

        const fastData: LineData[] = indData
          .filter((d) => d.value !== undefined)
          .map((d) => ({ time: toChartTime(d.time) as any, value: d.value! }));

        const slowData: LineData[] = indData
          .filter((d) => d.alt !== undefined)
          .map((d) => ({ time: toChartTime(d.time) as any, value: d.alt! }));

        const maxPoints = getMaxSeriesPoints(containerRef.current);
        const preparedFastData = prepareLineSeriesData(fastData, (d) => d.value, maxPoints);
        const preparedSlowData = prepareLineSeriesData(slowData, (d) => d.value, maxPoints);
        fastSeries.setData(preparedFastData);
        slowSeries.setData(preparedSlowData);

        overlaySeriesRef.current.push(fastSeries, slowSeries);
      }
    });
  }, [overlayIndicators, indicatorData, data]);

  // Render Bollinger Bands (3 separate lines: upper, middle, lower)
  useEffect(() => {
    if (!chartRef.current || !data.length) return;

    // Remove existing Bollinger series
    if (bollingerUpperRef.current) {
      try {
        chartRef.current.removeSeries(bollingerUpperRef.current);
      } catch {
        // Series might already be removed
      }
      bollingerUpperRef.current = null;
    }
    if (bollingerMiddleRef.current) {
      try {
        chartRef.current.removeSeries(bollingerMiddleRef.current);
      } catch {
        // Series might already be removed
      }
      bollingerMiddleRef.current = null;
    }
    if (bollingerLowerRef.current) {
      try {
        chartRef.current.removeSeries(bollingerLowerRef.current);
      } catch {
        // Series might already be removed
      }
      bollingerLowerRef.current = null;
    }

    if (showBollinger) {
      const bollingerData = indicatorData.bollinger;
      if (bollingerData && bollingerData.length > 0) {
        // Filter and map data for each band
        const upperData: LineData[] = bollingerData
          .filter((d) => d.upper !== undefined)
          .map((d) => ({ time: toChartTime(d.time) as any, value: d.upper! }));

        const middleData: LineData[] = bollingerData
          .filter((d) => d.middle !== undefined)
          .map((d) => ({ time: toChartTime(d.time) as any, value: d.middle! }));

        const lowerData: LineData[] = bollingerData
          .filter((d) => d.lower !== undefined)
          .map((d) => ({ time: toChartTime(d.time) as any, value: d.lower! }));

        // Upper band (red/pink)
        if (upperData.length > 0) {
          bollingerUpperRef.current = chartRef.current.addLineSeries({
            color: "#ef4444",
            lineWidth: 1,
            priceLineVisible: false,
            lastValueVisible: false,
            crosshairMarkerVisible: false,
            title: "BB Upper",
          });
          const maxPoints = getMaxSeriesPoints(containerRef.current);
          const preparedUpperData = prepareLineSeriesData(upperData, (d) => d.value, maxPoints);
          bollingerUpperRef.current.setData(preparedUpperData);
        }

        // Middle band (blue)
        if (middleData.length > 0) {
          bollingerMiddleRef.current = chartRef.current.addLineSeries({
            color: "#3b82f6",
            lineWidth: 1,
            lineStyle: LineStyle.Dashed,
            priceLineVisible: false,
            lastValueVisible: false,
            crosshairMarkerVisible: false,
            title: "BB Middle",
          });
          const maxPoints = getMaxSeriesPoints(containerRef.current);
          const preparedMiddleData = prepareLineSeriesData(middleData, (d) => d.value, maxPoints);
          bollingerMiddleRef.current.setData(preparedMiddleData);
        }

        // Lower band (green)
        if (lowerData.length > 0) {
          bollingerLowerRef.current = chartRef.current.addLineSeries({
            color: "#22c55e",
            lineWidth: 1,
            priceLineVisible: false,
            lastValueVisible: false,
            crosshairMarkerVisible: false,
            title: "BB Lower",
          });
          const maxPoints = getMaxSeriesPoints(containerRef.current);
          const preparedLowerData = prepareLineSeriesData(lowerData, (d) => d.value, maxPoints);
          bollingerLowerRef.current.setData(preparedLowerData);
        }
      }
    }
  }, [showBollinger, indicatorData.bollinger, data]);

  // Render Donchian Channels
  const showDonchian = activeIndicators.includes("donchian");
  useEffect(() => {
    if (!chartRef.current || !data.length) return;

    // Remove existing Donchian series
    if (donchianUpperRef.current) {
      try {
        chartRef.current.removeSeries(donchianUpperRef.current);
      } catch {
        // Series might already be removed
      }
      donchianUpperRef.current = null;
    }
    if (donchianMiddleRef.current) {
      try {
        chartRef.current.removeSeries(donchianMiddleRef.current);
      } catch {
        // Series might already be removed
      }
      donchianMiddleRef.current = null;
    }
    if (donchianLowerRef.current) {
      try {
        chartRef.current.removeSeries(donchianLowerRef.current);
      } catch {
        // Series might already be removed
      }
      donchianLowerRef.current = null;
    }

    if (showDonchian) {
      const donchianData = indicatorData.donchian;
      if (donchianData && donchianData.length > 0) {
        // Filter and map data for each band
        const upperData: LineData[] = donchianData
          .filter((d) => d.upper !== undefined)
          .map((d) => ({ time: toChartTime(d.time) as any, value: d.upper! }));

        const middleData: LineData[] = donchianData
          .filter((d) => d.middle !== undefined)
          .map((d) => ({ time: toChartTime(d.time) as any, value: d.middle! }));

        const lowerData: LineData[] = donchianData
          .filter((d) => d.lower !== undefined)
          .map((d) => ({ time: toChartTime(d.time) as any, value: d.lower! }));

        // Upper band (teal)
        if (upperData.length > 0) {
          donchianUpperRef.current = chartRef.current.addLineSeries({
            color: "#14b8a6",
            lineWidth: 1,
            priceLineVisible: false,
            lastValueVisible: false,
            crosshairMarkerVisible: false,
            title: "DC Upper",
          });
          const maxPoints = getMaxSeriesPoints(containerRef.current);
          const preparedUpperData = prepareLineSeriesData(upperData, (d) => d.value, maxPoints);
          donchianUpperRef.current.setData(preparedUpperData);
        }

        // Middle band (teal, dashed)
        if (middleData.length > 0) {
          donchianMiddleRef.current = chartRef.current.addLineSeries({
            color: "#5eead4",
            lineWidth: 1,
            lineStyle: LineStyle.Dashed,
            priceLineVisible: false,
            lastValueVisible: false,
            crosshairMarkerVisible: false,
            title: "DC Middle",
          });
          const maxPoints = getMaxSeriesPoints(containerRef.current);
          const preparedMiddleData = prepareLineSeriesData(middleData, (d) => d.value, maxPoints);
          donchianMiddleRef.current.setData(preparedMiddleData);
        }

        // Lower band (teal)
        if (lowerData.length > 0) {
          donchianLowerRef.current = chartRef.current.addLineSeries({
            color: "#14b8a6",
            lineWidth: 1,
            priceLineVisible: false,
            lastValueVisible: false,
            crosshairMarkerVisible: false,
            title: "DC Lower",
          });
          const maxPoints = getMaxSeriesPoints(containerRef.current);
          const preparedLowerData = prepareLineSeriesData(lowerData, (d) => d.value, maxPoints);
          donchianLowerRef.current.setData(preparedLowerData);
        }
      }
    }
  }, [showDonchian, indicatorData.donchian, data]);

  // Render S/R swing zones (short line segments)
  useEffect(() => {
    // Safety check - ensure chart exists
    if (!chartRef.current || !adjustedSwingLevels) return;

    // A. CLEANUP: Remove old lines before drawing new ones
    levelSeriesRef.current.forEach((series) => {
      try {
        chartRef.current?.removeSeries(series);
      } catch {
        // Series might already be removed
      }
    });
    levelSeriesRef.current = [];

    if (adjustedSwingLevels.length === 0) return;

    // B. DRAW NEW LINES - Create a separate LineSeries for EACH level
    adjustedSwingLevels.forEach((level) => {
      const series = chartRef.current!.addLineSeries({
        color: level.type === "support" ? "#22c55e" : "#ef4444",
        lineWidth: 2,
        crosshairMarkerVisible: false,
        lastValueVisible: false, // Hides the price label on the axis
        priceLineVisible: false, // Ensures NO infinite horizontal line
      });

      // Set the TWO points: Start and End - forces line to exist ONLY between these times
      // Handle case where start_ts === end_ts (single point, no duplicate)
      if (level.start_ts === level.end_ts) {
        // Single point
        series.setData([{ time: toChartTime(level.start_ts) as any, value: level.price }]);
      } else {
        // Two points, ensure sorted
        const points = [
          { time: toChartTime(level.start_ts) as any, value: level.price },
          { time: toChartTime(level.end_ts) as any, value: level.price },
        ].sort((a, b) => (a.time as number) - (b.time as number));
        series.setData(points);
      }

      levelSeriesRef.current.push(series);
    });

    // Cleanup function when levels change or component unmounts
    return () => {
      levelSeriesRef.current.forEach((s) => {
        try {
          chartRef.current?.removeSeries(s);
        } catch {
          // Ignore if already removed
        }
      });
      levelSeriesRef.current = [];
    };
  }, [adjustedSwingLevels, mounted, showAtr, showRsi, showMacd, showWilliams, showObv]);

  // Update trade markers
  useEffect(() => {
    if (!seriesRef.current) return;

    const tradeMarkers =
      trades && trades.length > 0
        ? trades.flatMap((t) => {
            const pnlPercent =
              typeof t.pnl_percent === "number" && Number.isFinite(t.pnl_percent)
                ? t.pnl_percent
                : t.pnl_pct;

            return [
              {
                time: toChartTime(t.entry_time) as any,
                position: t.type === "LONG" ? ("belowBar" as const) : ("aboveBar" as const),
                color: t.type === "LONG" ? "#22c55e" : "#ef4444",
                shape: t.type === "LONG" ? ("arrowUp" as const) : ("arrowDown" as const),
                text: t.type === "LONG" ? "Buy" : "Sell",
              },
              {
                time: toChartTime(t.exit_time) as any,
                position: t.type === "LONG" ? ("aboveBar" as const) : ("belowBar" as const),
                color: t.pnl >= 0 ? "#22c55e" : "#ef4444",
                shape: "circle" as const,
                text:
                  typeof pnlPercent === "number" && Number.isFinite(pnlPercent)
                    ? `${pnlPercent >= 0 ? "+" : ""}${pnlPercent.toFixed(2)}%`
                    : "Exit",
              },
            ];
          })
        : [];

    // EMA crossover markers (fast value crosses slow alt)
    const emaMarkers: any[] = [];
    const emaData = indicatorData.ema;
    if (activeIndicators.includes("ema") && emaData && emaData.length > 1) {
      for (let i = 1; i < emaData.length; i++) {
        const prev = emaData[i - 1];
        const curr = emaData[i];
        if (
          prev?.value === undefined ||
          prev?.alt === undefined ||
          curr?.value === undefined ||
          curr?.alt === undefined
        ) {
          continue;
        }

        const prevFast = prev.value;
        const prevSlow = prev.alt;
        const currFast = curr.value;
        const currSlow = curr.alt;

        const crossUp = prevFast <= prevSlow && currFast > currSlow;
        const crossDown = prevFast >= prevSlow && currFast < currSlow;

        if (crossUp) {
          emaMarkers.push({
            time: toChartTime(curr.time) as any,
            position: "belowBar" as const,
            color: INDICATOR_COLORS.ema_fast,
            shape: "triangleUp" as const,
            text: "EMA↑",
          });
        } else if (crossDown) {
          emaMarkers.push({
            time: toChartTime(curr.time) as any,
            position: "aboveBar" as const,
            color: INDICATOR_COLORS.ema_slow,
            shape: "triangleDown" as const,
            text: "EMA↓",
          });
        }
      }
    }

    const markers = [...tradeMarkers, ...emaMarkers];
    // Sort markers by time to satisfy lightweight-charts requirement
    markers.sort((a, b) => (a.time as number) - (b.time as number));
    seriesRef.current.setMarkers(markers);
  }, [trades, indicatorData.ema, activeIndicators]);

  return (
    <div ref={containerRef} className={cn("relative flex w-full flex-1 flex-col", className)}>
      {/* Initial loading overlay — keeps chart container in the DOM so lightweight-charts
          canvas is never destroyed and the chart creation effect doesn't need to re-run. */}
      {isLoading && (
        <div className="absolute inset-0 z-20 flex items-center justify-center rounded-lg bg-background/80 backdrop-blur-[2px]">
          <div className="flex flex-col items-center gap-3">
            <Loader2 className="h-8 w-8 animate-spin text-primary" />
            <span className="font-mono text-sm text-muted-foreground">Loading market data...</span>
          </div>
        </div>
      )}
      {/* Main Price Chart */}
      <div
        id="main-chart"
        className={cn("relative flex-1 flex-shrink-0", compact ? "min-h-[200px]" : "min-h-[500px]")}
      >
        {/* Lazy Loading Indicator - left, just below OHLC */}
        {isLoadingMore && (
          <div className="pointer-events-none absolute left-2 top-10 z-10 flex items-center gap-2 rounded border border-border/50 bg-card/90 px-3 py-1.5 font-mono text-xs backdrop-blur-sm">
            <Loader2 className="h-3 w-3 animate-spin text-primary" />
            <span className="text-muted-foreground">Loading historical data...</span>
          </div>
        )}
        {/* End of Data Indicator */}
        {hasReachedEnd && data.length > 0 && (
          <div className="pointer-events-none absolute right-2 top-2 z-10 rounded border border-border/50 bg-card/90 px-3 py-1.5 font-mono text-xs text-muted-foreground backdrop-blur-sm">
            No more historical data
          </div>
        )}
        {/* OHLC Info Panel */}
        {hoveredCandle && (
          <div className="pointer-events-none absolute left-2 top-2 z-10 flex flex-wrap gap-x-3 gap-y-0.5 rounded border border-border/50 bg-card/90 px-2 py-1 font-mono text-xs backdrop-blur-sm sm:gap-x-4 sm:px-3 sm:py-1.5">
            {chartType === "line" ? (
              <span>
                <span className="text-muted-foreground">Price:</span>{" "}
                <span className="text-foreground">
                  {hoveredCandle.close.toFixed(priceDecimals)}
                </span>
              </span>
            ) : (
              <>
                <span>
                  <span className="text-muted-foreground">O:</span>{" "}
                  <span className="text-foreground">
                    {hoveredCandle.open.toFixed(priceDecimals)}
                  </span>
                </span>
                <span>
                  <span className="text-muted-foreground">H:</span>{" "}
                  <span className="text-green-400">
                    {hoveredCandle.high.toFixed(priceDecimals)}
                  </span>
                </span>
                <span>
                  <span className="text-muted-foreground">L:</span>{" "}
                  <span className="text-red-400">{hoveredCandle.low.toFixed(priceDecimals)}</span>
                </span>
                <span>
                  <span className="text-muted-foreground">C:</span>{" "}
                  <span className="text-foreground">
                    {hoveredCandle.close.toFixed(priceDecimals)}
                  </span>
                </span>
              </>
            )}

            {/* Trade Entry/Exit if present */}
            {isDisplayablePrice(hoveredCandle.entryPrice) && (
              <span className="border-l border-border/50 pl-4">
                <span className="text-muted-foreground">Entry:</span>{" "}
                <span
                  className={hoveredCandle.tradeType === "LONG" ? "text-green-400" : "text-red-400"}
                >
                  {hoveredCandle.entryPrice.toFixed(priceDecimals)}
                </span>
              </span>
            )}
            {isDisplayablePrice(hoveredCandle.exitPrice) && (
              <span>
                <span className="text-muted-foreground">Exit:</span>{" "}
                <span className="text-yellow-400">
                  {hoveredCandle.exitPrice.toFixed(priceDecimals)}
                </span>
              </span>
            )}
          </div>
        )}
      </div>

      {/* ATR Sub-Chart */}
      {showAtr && (
        <div className="relative">
          <div id="atr-chart" style={{ height: compact ? 80 : 120 }} />
          <div className="pointer-events-none absolute left-2 top-1 z-10 font-mono text-[10px] text-muted-foreground">
            ATR ({atrParams.period})
          </div>
        </div>
      )}

      {/* RSI Sub-Chart */}
      {showRsi && (
        <div className="relative">
          <div id="rsi-chart" style={{ height: compact ? 80 : 120 }} />
          <div className="pointer-events-none absolute left-2 top-1 z-10 font-mono text-[10px] text-muted-foreground">
            RSI ({rsiParams.period})
          </div>
        </div>
      )}

      {/* Williams %R Sub-Chart */}
      {showWilliams && (
        <div className="relative">
          <div id="williams-chart" style={{ height: compact ? 80 : 120 }} />
          <div className="pointer-events-none absolute left-2 top-1 z-10 font-mono text-[10px] text-muted-foreground">
            Williams %R ({williamsParams.period})
          </div>
        </div>
      )}

      {/* OBV Sub-Chart */}
      {showObv && (
        <div className="relative">
          <div id="obv-chart" style={{ height: compact ? 80 : 120 }} />
          <div className="pointer-events-none absolute left-2 top-1 z-10 font-mono text-[10px] text-muted-foreground">
            OBV
          </div>
        </div>
      )}

      {/* MACD Sub-Chart */}
      {showMacd && (
        <div className="relative">
          <div id="macd-chart" style={{ height: compact ? 100 : 150 }} />
          <div className="pointer-events-none absolute left-2 top-1 z-10 font-mono text-[10px] text-muted-foreground">
            MACD ({macdParams.fast}, {macdParams.slow}, {macdParams.signal})
          </div>
        </div>
      )}
    </div>
  );
}
