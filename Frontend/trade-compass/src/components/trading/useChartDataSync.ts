// Hook that keeps the main chart series and indicator reference series
// in sync with the latest candle data.
// Extracted from TradingChart.tsx.

import { useEffect, type MutableRefObject } from "react";
import type { IChartApi, ISeriesApi, CandlestickData, LineData } from "lightweight-charts";
import type { Candle, ChartType } from "@/types/trading";
import { logger } from "@/lib/logger";
import { toChartTime } from "@/lib/chartTime";
import { sortAndDeduplicateData } from "./chartDataUtils";
import { buildPriceFormat } from "./chartOptions";

export interface UseChartDataSyncParams {
  data: Candle[];
  chartType: ChartType;
  priceDecimals: number;
  chartRef: MutableRefObject<IChartApi | null>;
  seriesRef: MutableRefObject<
    ISeriesApi<"Candlestick"> | ISeriesApi<"Bar"> | ISeriesApi<"Line"> | null
  >;
  indicatorRefSeriesRef: MutableRefObject<Map<string, ISeriesApi<"Line">>>;
}

/**
 * Syncs candle data to the main chart series and updates all indicator
 * reference series whenever data changes.
 */
export function useChartDataSync({
  data,
  chartType,
  priceDecimals,
  chartRef,
  seriesRef,
  indicatorRefSeriesRef,
}: UseChartDataSyncParams): void {
  // ---- Update main chart data ----
  useEffect(() => {
    if (!seriesRef.current || !chartRef.current || data.length === 0) return;
    const priceFormatUpdate = buildPriceFormat(priceDecimals);

    if (chartType === "line") {
      const lineChartData: LineData[] = data.map((c) => ({
        time: toChartTime(c.time) as any,
        value: c.close,
      }));
      const sorted = sortAndDeduplicateData(lineChartData, (d) => d.value);
      logger.log("[Chart Update] Setting", sorted.length, "line points to chart");
      (seriesRef.current as ISeriesApi<"Line">).setData(sorted);
    } else {
      const chartData: CandlestickData[] = data.map((c) => ({
        time: toChartTime(c.time) as any,
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
      }));
      const sorted = sortAndDeduplicateData(chartData, (d) => d.close);
      logger.log("[Chart Update] Setting", sorted.length, "candles to chart");
      (seriesRef.current as ISeriesApi<"Candlestick">).setData(sorted);
    }
    seriesRef.current.applyOptions({ priceFormat: priceFormatUpdate });

    if (data.length > 0 && chartRef.current) {
      const visibleRange = chartRef.current.timeScale().getVisibleLogicalRange();
      if (visibleRange) {
        const visibleTo = visibleRange.to as number;
        if (visibleTo >= data.length - 50) {
          const totalCandles = data.length;
          const startIndex = Math.max(0, totalCandles - 200);
          try {
            chartRef.current
              .timeScale()
              .setVisibleLogicalRange({ from: startIndex, to: totalCandles - 1 });
            chartRef.current.timeScale().scrollToRealTime();
          } catch {
            chartRef.current.timeScale().fitContent();
          }
        }
      }
    }
  }, [data, priceDecimals, chartType]);

  // ---- Update reference series on indicator charts ----
  useEffect(() => {
    if (data.length === 0 || indicatorRefSeriesRef.current.size === 0) return;
    const refData = data.map((c) => ({ time: toChartTime(c.time) as any }));
    indicatorRefSeriesRef.current.forEach((series) => {
      try {
        series.setData(refData);
      } catch {
        /* chart/series was already removed */
      }
    });
  }, [data]);
}
