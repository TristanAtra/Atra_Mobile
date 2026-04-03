// Hook that manages Bollinger Bands and Donchian Channel overlays
// on the main price chart.
// Extracted from useChartOverlays.ts.

import { useEffect, type MutableRefObject } from "react";
import type { IChartApi, ISeriesApi, LineData } from "lightweight-charts";
import { LineStyle } from "lightweight-charts";
import type { Candle } from "@/types/trading";
import type { IndicatorDataPoint } from "@/types/indicators";
import { toChartTime } from "@/lib/chartTime";
import { getMaxSeriesPoints, prepareLineSeriesData } from "./chartDataUtils";

// ---------- public param type ----------

export interface UseChartBandsParams {
  data: Candle[];
  indicatorData: Partial<Record<string, IndicatorDataPoint[] | undefined>>;
  containerRef: MutableRefObject<HTMLDivElement | null>;

  chartRef: MutableRefObject<IChartApi | null>;
  bollingerUpperRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  bollingerMiddleRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  bollingerLowerRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  donchianUpperRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  donchianMiddleRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  donchianLowerRef: MutableRefObject<ISeriesApi<"Line"> | null>;

  showBollinger: boolean;
  showDonchian: boolean;
}

/**
 * Manages Bollinger Bands and Donchian Channel overlay series on the main chart.
 */
export function useChartBands({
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
}: UseChartBandsParams): void {
  // ---- Bollinger Bands ----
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

  // ---- Donchian Channels ----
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
}
