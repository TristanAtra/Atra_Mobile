// Hook that syncs indicator data (RSI, Williams, OBV, ATR, MACD) into their
// sub-chart series whenever props change.  Extracted from TradingChart.tsx.

import { useEffect, type MutableRefObject } from "react";
import type { ISeriesApi, LineData } from "lightweight-charts";
import type { Candle, RsiChartParams, WilliamsChartParams, MacdChartParams } from "@/types/trading";
import type { IndicatorDataPoint } from "@/types/indicators";
import { toChartTime } from "@/lib/chartTime";
import { getMaxSeriesPoints, prepareLineSeriesData, INDICATOR_COLORS } from "./chartDataUtils";

// ---------- public param type ----------

export interface UseChartIndicatorDataParams {
  data: Candle[];
  indicatorData: Partial<Record<string, IndicatorDataPoint[] | undefined>>;
  containerRef: MutableRefObject<HTMLDivElement | null>;

  // Flags
  showRsi: boolean;
  showWilliams: boolean;
  showObv: boolean;
  showAtr: boolean;
  showMacd: boolean;

  // Indicator params
  rsiParams: RsiChartParams;
  williamsParams: WilliamsChartParams;
  macdParams: MacdChartParams;

  // Series refs (filled by the main chart-creation effect)
  rsiSeriesRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  rsiOverboughtRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  rsiOversoldRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  williamsSeriesRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  williamsOverboughtRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  williamsOversoldRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  obvSeriesRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  obvDataRef: MutableRefObject<IndicatorDataPoint[] | undefined>;
  atrSeriesRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  macdHistogramRef: MutableRefObject<ISeriesApi<"Histogram"> | null>;
  macdLineRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  macdSignalRef: MutableRefObject<ISeriesApi<"Line"> | null>;
}

/**
 * Keeps indicator sub-chart series in sync with the latest indicator data and params.
 */
export function useChartIndicatorData({
  data,
  indicatorData,
  containerRef,
  showRsi,
  showWilliams,
  showObv,
  showAtr,
  showMacd,
  rsiParams,
  williamsParams,
  macdParams,
  rsiSeriesRef,
  rsiOverboughtRef,
  rsiOversoldRef,
  williamsSeriesRef,
  williamsOverboughtRef,
  williamsOversoldRef,
  obvSeriesRef,
  obvDataRef,
  atrSeriesRef,
  macdHistogramRef,
  macdLineRef,
  macdSignalRef,
}: UseChartIndicatorDataParams): void {
  // ---- RSI ----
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

  // ---- Williams %R ----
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
      williamsSeries.setData([]);
    }

    // Always update reference lines when params change
    if (data.length > 0) {
      const minTime = toChartTime(data[0].time);
      const maxTime = toChartTime(data[data.length - 1].time);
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

  // ---- OBV ----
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
      obvSeries.setData([]);
    }
  }, [showObv, indicatorData.obv, data]);

  // ---- ATR ----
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
      atrSeries.setData([]);
    }
  }, [showAtr, indicatorData.atr, data]);

  // ---- MACD ----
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
}
