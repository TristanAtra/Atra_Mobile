// Pure helper functions for chart creation: options factory, series helpers, etc.
// Extracted from useChartCreation.ts to keep per-file line counts manageable.

import {
  ColorType,
  CrosshairMode,
  LineStyle,
  type IChartApi,
  type LineWidth,
} from "lightweight-charts";
import type { Candle } from "@/types/trading";
import { logger } from "@/lib/logger";

/** Sync all indicator sub-charts to a given logical range from the main chart. */
export function syncIndicatorTimeScales(
  lr: { from: number; to: number },
  refs: {
    atrChartRef: { current: IChartApi | null };
    rsiChartRef: { current: IChartApi | null };
    williamsChartRef: { current: IChartApi | null };
    obvChartRef: { current: IChartApi | null };
    macdChartRef: { current: IChartApi | null };
  },
): void {
  refs.atrChartRef.current?.timeScale().setVisibleLogicalRange(lr);
  refs.rsiChartRef.current?.timeScale().setVisibleLogicalRange(lr);
  refs.williamsChartRef.current?.timeScale().setVisibleLogicalRange(lr);
  refs.obvChartRef.current?.timeScale().setVisibleLogicalRange(lr);
  refs.macdChartRef.current?.timeScale().setVisibleLogicalRange(lr);
}

/** Remove all chart instances and null out all refs. */
export function cleanupAllChartRefs(p: {
  chartRef: { current: IChartApi | null };
  atrChartRef: { current: IChartApi | null };
  rsiChartRef: { current: IChartApi | null };
  macdChartRef: { current: IChartApi | null };
  williamsChartRef: { current: IChartApi | null };
  obvChartRef: { current: IChartApi | null };
  atrSeriesRef: { current: unknown };
  rsiSeriesRef: { current: unknown };
  rsiOverboughtRef: { current: unknown };
  rsiOversoldRef: { current: unknown };
  williamsSeriesRef: { current: unknown };
  williamsOverboughtRef: { current: unknown };
  williamsOversoldRef: { current: unknown };
  obvSeriesRef: { current: unknown };
  macdHistogramRef: { current: unknown };
  macdLineRef: { current: unknown };
  macdSignalRef: { current: unknown };
  seriesRef: { current: unknown };
  levelSeriesRef: { current: unknown[] };
  overlaySeriesRef: { current: unknown[] };
  bollingerUpperRef: { current: unknown };
  bollingerMiddleRef: { current: unknown };
  bollingerLowerRef: { current: unknown };
  donchianUpperRef: { current: unknown };
  donchianMiddleRef: { current: unknown };
  donchianLowerRef: { current: unknown };
  indicatorRefSeriesRef: { current: Map<string, unknown> };
  isInitializingRef: { current: boolean };
  lazyLoadDebounceRef: { current: ReturnType<typeof setTimeout> | null };
}): void {
  if (p.lazyLoadDebounceRef.current) {
    clearTimeout(p.lazyLoadDebounceRef.current);
    p.lazyLoadDebounceRef.current = null;
  }

  p.chartRef.current?.remove();
  p.atrChartRef.current?.remove();
  p.rsiChartRef.current?.remove();
  p.macdChartRef.current?.remove();
  p.williamsChartRef.current?.remove();
  p.obvChartRef.current?.remove();
  p.chartRef.current = null;
  p.atrChartRef.current = null;
  p.rsiChartRef.current = null;
  p.macdChartRef.current = null;
  p.williamsChartRef.current = null;
  p.obvChartRef.current = null;
  p.atrSeriesRef.current = null;
  p.rsiSeriesRef.current = null;
  p.rsiOverboughtRef.current = null;
  p.rsiOversoldRef.current = null;
  p.williamsSeriesRef.current = null;
  p.williamsOverboughtRef.current = null;
  p.williamsOversoldRef.current = null;
  p.obvSeriesRef.current = null;
  p.macdHistogramRef.current = null;
  p.macdLineRef.current = null;
  p.macdSignalRef.current = null;
  p.seriesRef.current = null;
  p.levelSeriesRef.current = [];
  p.overlaySeriesRef.current = [];
  p.bollingerUpperRef.current = null;
  p.bollingerMiddleRef.current = null;
  p.bollingerLowerRef.current = null;
  p.donchianUpperRef.current = null;
  p.donchianMiddleRef.current = null;
  p.donchianLowerRef.current = null;
  p.indicatorRefSeriesRef.current.clear();
  p.isInitializingRef.current = true;
}

/** Show the latest N candles by setting the visible logical range. */
export function showLatestCandles(chart: IChartApi, candles: Candle[], count: number = 200): void {
  if (!chart || candles.length === 0) return;
  const totalCandles = candles.length;
  const startIndex = Math.max(0, totalCandles - count);
  try {
    chart.timeScale().setVisibleLogicalRange({ from: startIndex, to: totalCandles - 1 });
    chart.timeScale().scrollToRealTime();
  } catch (e) {
    logger.warn("Failed to set visible logical range, using fitContent:", e);
    chart.timeScale().fitContent();
    try {
      chart.timeScale().scrollToRealTime();
    } catch (scrollError) {
      logger.warn("Failed to scroll to real time:", scrollError);
    }
  }
}

/** Compute minMove value from price decimals. */
export function createMinMove(priceDecimals: number): number {
  if (priceDecimals === 6) return 0.000001;
  if (priceDecimals === 5) return 0.00001;
  if (priceDecimals === 4) return 0.0001;
  if (priceDecimals === 3) return 0.001;
  return 0.01;
}

/** Build a custom price-format config for the main series. */
export function buildPriceFormat(priceDecimals: number) {
  return {
    type: "custom" as const,
    formatter: (price: number) => price.toFixed(priceDecimals),
    minMove: createMinMove(priceDecimals),
  };
}

/** Factory that returns lightweight-charts options. */
export function getChartOptions(showTimeScale: boolean, containerWidth: number) {
  return {
    width: containerWidth,
    layout: {
      background: { type: ColorType.Solid, color: "#fffcf6" },
      textColor: "#1a1a1a",
      fontFamily: "'JetBrains Mono', monospace",
      attributionLogo: false,
    },
    grid: { vertLines: { color: "#f0ebe3" }, horzLines: { color: "#f0ebe3" } },
    crosshair: {
      mode: CrosshairMode.Normal,
      vertLine: {
        color: "#6b7280",
        width: 1 as LineWidth,
        style: LineStyle.Dashed,
        labelBackgroundColor: "#faf7f2",
        labelVisible: showTimeScale,
      },
      horzLine: { visible: false, labelVisible: false },
    },
    rightPriceScale: {
      borderColor: "#e5e2dc",
      minimumWidth: 70,
      autoScale: true,
      scaleMargins: { top: 0.1, bottom: 0.1 },
    },
    leftPriceScale: {
      visible: false,
      borderColor: "#e5e2dc",
      minimumWidth: 60,
      autoScale: true,
      scaleMargins: { top: 0.8, bottom: 0.05 },
    },
    timeScale: {
      borderColor: "#e5e2dc",
      timeVisible: true,
      secondsVisible: false,
      visible: showTimeScale,
      rightOffset: 50,
      shiftVisibleRangeOnNewBar: false,
    },
    handleScroll: {
      mouseWheel: true,
      pressedMouseMove: true,
      horzTouchDrag: true,
      vertTouchDrag: true,
    },
    handleScale: { axisPressedMouseMove: true, mouseWheel: true, pinch: true },
  };
}
