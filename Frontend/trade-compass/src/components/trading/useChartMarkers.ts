// Hook that manages trade markers, EMA crossover markers, and
// swing-level (support/resistance) line segments on the main chart.
// Extracted from useChartOverlays.ts.

import { useEffect, type MutableRefObject } from "react";
import type { IChartApi, ISeriesApi } from "lightweight-charts";
import type { Trade, SwingLevel, IndicatorType } from "@/types/trading";
import type { IndicatorDataPoint } from "@/types/indicators";
import { toChartTime } from "@/lib/chartTime";
import { INDICATOR_COLORS } from "./chartDataUtils";

export interface UseChartMarkersParams {
  trades?: Trade[];
  activeIndicators: IndicatorType[];
  indicatorData: Partial<Record<IndicatorType, IndicatorDataPoint[] | undefined>>;
  adjustedSwingLevels: SwingLevel[];

  chartRef: MutableRefObject<IChartApi | null>;
  seriesRef: MutableRefObject<
    ISeriesApi<"Candlestick"> | ISeriesApi<"Bar"> | ISeriesApi<"Line"> | null
  >;
  levelSeriesRef: MutableRefObject<ISeriesApi<"Line">[]>;

  mounted: boolean;
  showAtr: boolean;
  showRsi: boolean;
  showMacd: boolean;
  showWilliams: boolean;
  showObv: boolean;
}

/**
 * Manages swing-level segments and trade/EMA crossover markers on the main chart.
 */
export function useChartMarkers({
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
}: UseChartMarkersParams): void {
  // ---- Swing-level segments (S/R zones) ----
  useEffect(() => {
    if (!chartRef.current || !adjustedSwingLevels) return;

    // CLEANUP: Remove old lines before drawing new ones
    levelSeriesRef.current.forEach((series) => {
      try {
        chartRef.current?.removeSeries(series);
      } catch {
        // Series might already be removed
      }
    });
    levelSeriesRef.current = [];

    if (adjustedSwingLevels.length === 0) return;

    // DRAW: Create a separate LineSeries for EACH level
    adjustedSwingLevels.forEach((level) => {
      const series = chartRef.current!.addLineSeries({
        color: level.type === "support" ? "#22c55e" : "#ef4444",
        lineWidth: 2,
        crosshairMarkerVisible: false,
        lastValueVisible: false,
        priceLineVisible: false,
      });

      if (level.start_ts === level.end_ts) {
        series.setData([{ time: toChartTime(level.start_ts) as any, value: level.price }]);
      } else {
        const points = [
          { time: toChartTime(level.start_ts) as any, value: level.price },
          { time: toChartTime(level.end_ts) as any, value: level.price },
        ].sort((a, b) => (a.time as number) - (b.time as number));
        series.setData(points);
      }

      levelSeriesRef.current.push(series);
    });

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

  // ---- Trade + EMA crossover markers ----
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
            text: "EMA\u2191",
          });
        } else if (crossDown) {
          emaMarkers.push({
            time: toChartTime(curr.time) as any,
            position: "aboveBar" as const,
            color: INDICATOR_COLORS.ema_slow,
            shape: "triangleDown" as const,
            text: "EMA\u2193",
          });
        }
      }
    }

    const markers = [...tradeMarkers, ...emaMarkers];
    // Sort markers by time to satisfy lightweight-charts requirement
    markers.sort((a, b) => (a.time as number) - (b.time as number));
    seriesRef.current.setMarkers(markers);
  }, [trades, indicatorData.ema, activeIndicators]);
}
