// Hook that manages overlay series rendered on the main chart:
//   - EMA / SMA crossover lines
//   - Delegates Bollinger Bands + Donchian Channels to useChartBands
//   - Delegates swing-level segments and markers to useChartMarkers
// Extracted from TradingChart.tsx.

import { useEffect, useMemo, type MutableRefObject } from "react";
import type { IChartApi, ISeriesApi, LineData } from "lightweight-charts";
import type { Candle, Trade, SwingLevel, IndicatorType } from "@/types/trading";
import type { IndicatorDataPoint } from "@/types/indicators";
import { toChartTime } from "@/lib/chartTime";
import { INDICATOR_COLORS, getMaxSeriesPoints, prepareLineSeriesData } from "./chartDataUtils";
import { useChartBands } from "./useChartBands";
import { useChartMarkers } from "./useChartMarkers";

// ---------- public param type ----------

export interface UseChartOverlaysParams {
  data: Candle[];
  trades?: Trade[];
  activeIndicators: IndicatorType[];
  indicatorData: Partial<Record<IndicatorType, IndicatorDataPoint[] | undefined>>;
  adjustedSwingLevels: SwingLevel[];
  containerRef: MutableRefObject<HTMLDivElement | null>;

  chartRef: MutableRefObject<IChartApi | null>;
  seriesRef: MutableRefObject<
    ISeriesApi<"Candlestick"> | ISeriesApi<"Bar"> | ISeriesApi<"Line"> | null
  >;
  overlaySeriesRef: MutableRefObject<ISeriesApi<"Line">[]>;
  levelSeriesRef: MutableRefObject<ISeriesApi<"Line">[]>;
  bollingerUpperRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  bollingerMiddleRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  bollingerLowerRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  donchianUpperRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  donchianMiddleRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  donchianLowerRef: MutableRefObject<ISeriesApi<"Line"> | null>;

  mounted: boolean;
  showAtr: boolean;
  showRsi: boolean;
  showMacd: boolean;
  showWilliams: boolean;
  showObv: boolean;
  showBollinger: boolean;
  showDonchian: boolean;
}

/**
 * Manages all overlay series that are drawn directly on the main price chart.
 */
export function useChartOverlays({
  data,
  trades,
  activeIndicators,
  indicatorData,
  adjustedSwingLevels,
  containerRef,
  chartRef,
  seriesRef,
  overlaySeriesRef,
  levelSeriesRef,
  bollingerUpperRef,
  bollingerMiddleRef,
  bollingerLowerRef,
  donchianUpperRef,
  donchianMiddleRef,
  donchianLowerRef,
  mounted,
  showAtr,
  showRsi,
  showMacd,
  showWilliams,
  showObv,
  showBollinger,
  showDonchian,
}: UseChartOverlaysParams): void {
  const overlayIndicators = useMemo(
    () => activeIndicators.filter((i) => ["ema", "sma"].includes(i)),
    [activeIndicators],
  );

  // ---- EMA / SMA overlay lines ----
  useEffect(() => {
    if (!chartRef.current || !data.length) return;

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

      const colors =
        indicator === "ema"
          ? { fast: INDICATOR_COLORS.ema_fast, slow: INDICATOR_COLORS.ema_slow }
          : { fast: INDICATOR_COLORS.sma_fast, slow: INDICATOR_COLORS.sma_slow };

      const fastSeries = chartRef.current!.addLineSeries({
        color: colors.fast,
        lineWidth: 2,
        priceLineVisible: false,
        lastValueVisible: true,
        crosshairMarkerVisible: false,
      });
      const slowSeries = chartRef.current!.addLineSeries({
        color: colors.slow,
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
      fastSeries.setData(prepareLineSeriesData(fastData, (d) => d.value, maxPoints));
      slowSeries.setData(prepareLineSeriesData(slowData, (d) => d.value, maxPoints));

      overlaySeriesRef.current.push(fastSeries, slowSeries);
    });
  }, [overlayIndicators, indicatorData, data]);

  // ---- Bollinger Bands + Donchian Channels (delegated) ----
  useChartBands({
    data,
    indicatorData,
    containerRef,
    chartRef,
    bollingerUpperRef,
    bollingerMiddleRef,
    bollingerLowerRef,
    donchianUpperRef,
    donchianMiddleRef,
    donchianLowerRef,
    showBollinger,
    showDonchian,
  });

  // ---- Swing levels + trade/EMA markers (delegated) ----
  useChartMarkers({
    trades,
    activeIndicators,
    indicatorData,
    adjustedSwingLevels,
    chartRef,
    seriesRef,
    levelSeriesRef,
    mounted,
    showAtr,
    showRsi,
    showMacd,
    showWilliams,
    showObv,
  });
}
