// Hook that creates the main chart and all indicator sub-charts, wires up
// crosshair sync, time-scale sync, resize handling, and the custom DOM-based
// horizontal crosshair overlay.
//
// Extracted from TradingChart.tsx to keep per-file line counts manageable.

import { useEffect } from "react";
import {
  createChart,
  CandlestickData,
  LineData,
  type ISeriesApi,
  type LineWidth,
} from "lightweight-charts";
import { logger } from "@/lib/logger";
import { toChartTime } from "@/lib/chartTime";

import { sortAndDeduplicateData } from "./chartDataUtils";
import {
  showLatestCandles,
  buildPriceFormat,
  getChartOptions,
  syncIndicatorTimeScales,
  cleanupAllChartRefs,
} from "./chartOptions";
import {
  createAtrSubChart,
  createRsiSubChart,
  createWilliamsSubChart,
  createObvSubChart,
  createMacdSubChart,
  type SubChartSyncContext,
} from "./createIndicatorSubCharts";
import { attachCrosshairOverlay, subscribeCrosshairHover } from "./chartCrosshairOverlay";
import { attachResizeHandler } from "./chartResizeHandler";
import type { UseChartCreationParams } from "./chartTypes";

export type { UseChartCreationParams } from "./chartTypes";

/**
 * Creates the main lightweight-chart and all indicator sub-charts, wires up
 * crosshair / time-scale sync, and handles resize.
 */
export function useChartCreation(p: UseChartCreationParams): void {
  useEffect(() => {
    if (!p.mounted || !p.containerRef.current) return;

    p.isInitializingRef.current = true;
    const container = p.containerRef.current;
    const mainChartContainer = container.querySelector("#main-chart") as HTMLElement;
    if (!mainChartContainer) return;

    const subH = p.compact ? 80 : 120;
    const macdH = p.compact ? 100 : 150;
    const indicatorHeights =
      (p.showAtr ? subH : 0) +
      (p.showRsi ? subH : 0) +
      (p.showMacd ? macdH : 0) +
      (p.showWilliams ? subH : 0) +
      (p.showObv ? subH : 0);
    const minMainHeight = p.compact ? 280 : 500;
    const containerHeight = container.clientHeight || window.innerHeight * 0.6;
    const mainHeight = Math.max(minMainHeight, containerHeight - indicatorHeights);

    // Cleanup previous charts
    p.chartRef.current?.remove();
    p.atrChartRef.current?.remove();
    p.rsiChartRef.current?.remove();
    p.macdChartRef.current?.remove();
    p.williamsChartRef.current?.remove();
    p.obvChartRef.current?.remove();

    // ---- Create main chart ----
    const chart = createChart(mainChartContainer, {
      ...getChartOptions(true, container.clientWidth),
      height: mainHeight,
    });
    const priceFormatOpts = buildPriceFormat(p.priceDecimals);

    let mainSeries: ISeriesApi<"Candlestick"> | ISeriesApi<"Bar"> | ISeriesApi<"Line">;
    if (p.chartType === "bar") {
      mainSeries = chart.addBarSeries({
        upColor: "#16a34a",
        downColor: "#dc2626",
        priceFormat: priceFormatOpts,
      });
    } else if (p.chartType === "line") {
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

    p.chartRef.current = chart;
    p.seriesRef.current = mainSeries;
    p.levelSeriesRef.current = [];
    p.overlaySeriesRef.current = [];

    // ---- Crosshair -> hovered candle state ----
    subscribeCrosshairHover(
      chart,
      mainSeries,
      p.tradeIndexRef,
      p.lastHoveredPanelRef,
      p.setHoveredCandle,
    );

    // ---- Set initial data ----
    if (p.data.length > 0) {
      if (p.chartType === "line") {
        const lineChartData: LineData[] = p.data.map((c) => ({
          time: toChartTime(c.time) as any,
          value: c.close,
        }));
        (mainSeries as ISeriesApi<"Line">).setData(
          sortAndDeduplicateData(lineChartData, (d) => d.value),
        );
      } else {
        const ohlcData: CandlestickData[] = p.data.map((c) => ({
          time: toChartTime(c.time) as any,
          open: c.open,
          high: c.high,
          low: c.low,
          close: c.close,
        }));
        (mainSeries as ISeriesApi<"Candlestick">).setData(
          sortAndDeduplicateData(ohlcData, (d) => d.close),
        );
      }
      const persistedRange =
        p.initialVisibleRange &&
        Number.isFinite(p.initialVisibleRange.from) &&
        Number.isFinite(p.initialVisibleRange.to)
          ? p.initialVisibleRange
          : null;
      const savedRange = persistedRange ?? p.lastVisibleRangeRef.current;
      if (savedRange && Number.isFinite(savedRange.from) && Number.isFinite(savedRange.to)) {
        const totalBars = p.data.length;
        const from = Math.max(0, Math.min(savedRange.from, totalBars - 1));
        const to = Math.max(from + 1, Math.min(savedRange.to, totalBars));
        try {
          chart.timeScale().setVisibleLogicalRange({ from, to });
        } catch (e) {
          logger.warn("[Chart Init] Failed to restore range:", e);
          showLatestCandles(chart, p.data, 200);
        }
      } else {
        showLatestCandles(chart, p.data, 200);
      }
    }

    // ---- Reference time series for indicator charts ----
    const refData = p.data.map((c) => ({ time: toChartTime(c.time) as any }));
    const syncCtx: SubChartSyncContext = {
      mainChart: chart,
      mainSeries,
      isSyncingTimeScaleRef: p.isSyncingTimeScaleRef,
    };

    // ---- Create indicator sub-charts ----
    if (p.showAtr) {
      const result = createAtrSubChart(
        container,
        subH,
        p.data,
        p.indicatorData.atr,
        refData,
        p.indicatorRefSeriesRef.current,
        syncCtx,
      );
      if (result) {
        p.atrChartRef.current = result.chart;
        p.atrSeriesRef.current = result.series;
      }
    }

    if (p.showRsi) {
      const result = createRsiSubChart(
        container,
        subH,
        p.data,
        p.indicatorData.rsi,
        p.rsiParams,
        refData,
        p.indicatorRefSeriesRef.current,
        syncCtx,
      );
      if (result) {
        p.rsiChartRef.current = result.chart;
        p.rsiSeriesRef.current = result.series;
        p.rsiOversoldRef.current = result.oversoldSeries;
        p.rsiOverboughtRef.current = result.overboughtSeries;
      }
    }

    if (p.showWilliams) {
      const result = createWilliamsSubChart(
        container,
        subH,
        p.data,
        p.indicatorData.williams,
        p.williamsParams,
        refData,
        p.indicatorRefSeriesRef.current,
        syncCtx,
      );
      if (result) {
        p.williamsChartRef.current = result.chart;
        p.williamsSeriesRef.current = result.series;
        p.williamsOversoldRef.current = result.oversoldSeries;
        p.williamsOverboughtRef.current = result.overboughtSeries;
      }
    }

    if (p.showObv) {
      const result = createObvSubChart(
        container,
        subH,
        p.indicatorData.obv,
        p.obvDataRef,
        refData,
        p.indicatorRefSeriesRef.current,
        syncCtx,
      );
      if (result) {
        p.obvChartRef.current = result.chart;
        p.obvSeriesRef.current = result.series;
      }
    }

    if (p.showMacd) {
      const result = createMacdSubChart(
        container,
        macdH,
        p.indicatorData.macd,
        refData,
        p.indicatorRefSeriesRef.current,
        syncCtx,
        p.rsiChartRef,
        p.rsiSeriesRef,
      );
      if (result) {
        p.macdChartRef.current = result.chart;
        p.macdHistogramRef.current = result.histogramSeries;
        p.macdLineRef.current = result.lineSeries;
        p.macdSignalRef.current = result.signalSeries;
      }
    }

    // ---- Main -> all indicator time-scale sync ----
    const indicatorRefs = {
      atrChartRef: p.atrChartRef,
      rsiChartRef: p.rsiChartRef,
      williamsChartRef: p.williamsChartRef,
      obvChartRef: p.obvChartRef,
      macdChartRef: p.macdChartRef,
    };
    chart.timeScale().subscribeVisibleLogicalRangeChange((lr) => {
      if (lr && !p.isSyncingTimeScaleRef.current) {
        p.isSyncingTimeScaleRef.current = true;
        syncIndicatorTimeScales(lr, indicatorRefs);
        p.isSyncingTimeScaleRef.current = false;
      }
    });

    // ---- Initial alignment ----
    setTimeout(() => {
      if (p.data.length > 0) {
        showLatestCandles(chart, p.data, 200);
        const lr = chart.timeScale().getVisibleLogicalRange();
        if (lr) syncIndicatorTimeScales(lr, indicatorRefs);
        p.isInitializingRef.current = false;
      }
    }, 100);

    // ---- Resize + crosshair overlays ----
    const resizeCleanup = attachResizeHandler(
      container,
      {
        containerRef: p.containerRef,
        chartRef: p.chartRef,
        atrChartRef: p.atrChartRef,
        rsiChartRef: p.rsiChartRef,
        macdChartRef: p.macdChartRef,
        williamsChartRef: p.williamsChartRef,
        obvChartRef: p.obvChartRef,
      },
      minMainHeight,
      p.compact,
      p.showAtr,
      p.showRsi,
      p.showMacd,
      p.showWilliams,
      p.showObv,
    );

    const crosshairCleanup = attachCrosshairOverlay(
      mainChartContainer,
      mainSeries,
      p.priceDecimals,
    );

    // ---- Cleanup ----
    return () => {
      crosshairCleanup.destroy();
      resizeCleanup.destroy();
      cleanupAllChartRefs(p);
    };
  }, [
    p.mounted,
    p.chartType,
    p.compact,
    p.showAtr,
    p.showRsi,
    p.showMacd,
    p.showWilliams,
    p.showObv,
    p.rsiParams.overbought,
    p.rsiParams.oversold,
    p.williamsParams.oversold,
    p.williamsParams.overbought,
  ]);
}
