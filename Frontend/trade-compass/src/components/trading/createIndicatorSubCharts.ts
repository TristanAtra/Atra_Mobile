// Pure functions that create indicator sub-charts (ATR, RSI, Williams, OBV, MACD)
// and wire up crosshair + time-scale sync to the main chart.
// Extracted from useChartCreation.ts.

import {
  createChart,
  LineStyle,
  type IChartApi,
  type ISeriesApi,
  type LineData,
} from "lightweight-charts";
import type { IndicatorDataPoint } from "@/types/indicators";
import type { Candle, RsiChartParams, WilliamsChartParams } from "@/types/trading";
import { logger } from "@/lib/logger";
import { toChartTime } from "@/lib/chartTime";
import {
  INDICATOR_COLORS,
  OBV_PRICE_FORMAT,
  getMaxSeriesPoints,
  prepareLineSeriesData,
} from "./chartDataUtils";
import { getChartOptions } from "./chartOptions";

// ---------- shared helper types ----------

export interface SubChartSyncContext {
  mainChart: IChartApi;
  mainSeries: ISeriesApi<"Candlestick"> | ISeriesApi<"Bar"> | ISeriesApi<"Line">;
  isSyncingTimeScaleRef: { current: boolean };
}

// ---------- internal helpers ----------

function createSubChart(
  container: HTMLElement,
  selector: string,
  height: number,
): IChartApi | null {
  const el = container.querySelector(selector) as HTMLElement;
  if (!el) return null;
  return createChart(el, { ...getChartOptions(false, container.clientWidth), height });
}

function syncCrosshairToMain(ctx: SubChartSyncContext, ic: IChartApi, is: ISeriesApi<any>): void {
  ctx.mainChart.subscribeCrosshairMove((pm) => {
    if (pm.time && is && ic) {
      try {
        ic.setCrosshairPosition(NaN, pm.time, is);
      } catch {
        /* */
      }
    } else {
      ic?.clearCrosshairPosition();
    }
  });
  ic.subscribeCrosshairMove((pm) => {
    if (pm.time && ctx.mainSeries && ctx.mainChart) {
      try {
        ctx.mainChart.setCrosshairPosition(NaN, pm.time, ctx.mainSeries);
      } catch {
        /* */
      }
    } else {
      ctx.mainChart?.clearCrosshairPosition();
    }
  });
}

function syncTimeScaleToMain(ctx: SubChartSyncContext, ic: IChartApi): void {
  ic.timeScale().subscribeVisibleLogicalRangeChange((lr) => {
    if (lr && ctx.mainChart && !ctx.isSyncingTimeScaleRef.current) {
      ctx.isSyncingTimeScaleRef.current = true;
      ctx.mainChart.timeScale().setVisibleLogicalRange(lr);
      ctx.isSyncingTimeScaleRef.current = false;
    }
  });
}

function addRefSeries(
  ic: IChartApi,
  refData: Array<{ time: any }>,
  refMap: Map<string, ISeriesApi<"Line">>,
  key: string,
): void {
  const rs = ic.addLineSeries({
    lastValueVisible: false,
    priceLineVisible: false,
    crosshairMarkerVisible: false,
    color: "transparent",
  });
  rs.setData(refData);
  refMap.set(key, rs);
}

// ---------- per-indicator creation ----------

export interface AtrResult {
  chart: IChartApi;
  series: ISeriesApi<"Line">;
}

export function createAtrSubChart(
  container: HTMLElement,
  height: number,
  data: Candle[],
  indicatorData: IndicatorDataPoint[] | undefined,
  refData: Array<{ time: any }>,
  refMap: Map<string, ISeriesApi<"Line">>,
  ctx: SubChartSyncContext,
): AtrResult | null {
  const sc = createSubChart(container, "#atr-chart", height);
  if (!sc) return null;

  const s = sc.addLineSeries({
    color: INDICATOR_COLORS.atr,
    lineWidth: 2,
    priceLineVisible: false,
  });
  addRefSeries(sc, refData, refMap, "atr");
  sc.priceScale("right").applyOptions({ scaleMargins: { top: 0.1, bottom: 0.1 } });

  if (indicatorData && indicatorData.length > 0) {
    const ld: LineData[] = indicatorData
      .filter((x) => x.value !== undefined)
      .map((x) => ({ time: toChartTime(x.time) as any, value: x.value! }));
    s.setData(prepareLineSeriesData(ld, (x) => x.value, getMaxSeriesPoints(container)));
  }

  syncCrosshairToMain(ctx, sc, s);
  syncTimeScaleToMain(ctx, sc);
  return { chart: sc, series: s };
}

export interface RsiResult {
  chart: IChartApi;
  series: ISeriesApi<"Line">;
  oversoldSeries: ISeriesApi<"Line">;
  overboughtSeries: ISeriesApi<"Line">;
}

export function createRsiSubChart(
  container: HTMLElement,
  height: number,
  data: Candle[],
  indicatorData: IndicatorDataPoint[] | undefined,
  rsiParams: RsiChartParams,
  refData: Array<{ time: any }>,
  refMap: Map<string, ISeriesApi<"Line">>,
  ctx: SubChartSyncContext,
): RsiResult | null {
  const sc = createSubChart(container, "#rsi-chart", height);
  if (!sc) return null;

  const s = sc.addLineSeries({
    color: INDICATOR_COLORS.rsi,
    lineWidth: 2,
    priceLineVisible: false,
  });
  const oversold = sc.addLineSeries({
    color: "rgba(239, 68, 68, 0.5)",
    lineWidth: 1,
    lineStyle: LineStyle.Dashed,
    priceLineVisible: false,
    lastValueVisible: false,
  });
  const overbought = sc.addLineSeries({
    color: "rgba(34, 197, 94, 0.5)",
    lineWidth: 1,
    lineStyle: LineStyle.Dashed,
    priceLineVisible: false,
    lastValueVisible: false,
  });
  addRefSeries(sc, refData, refMap, "rsi");
  sc.priceScale("right").applyOptions({ scaleMargins: { top: 0.1, bottom: 0.1 } });

  if (indicatorData && indicatorData.length > 0) {
    const ld: LineData[] = indicatorData
      .filter((x) => x.value !== undefined)
      .map((x) => ({ time: toChartTime(x.time) as any, value: x.value! }));
    s.setData(prepareLineSeriesData(ld, (x) => x.value, getMaxSeriesPoints(container)));
    if (data.length > 0) {
      const t0 = toChartTime(data[0].time);
      const t1 = toChartTime(data[data.length - 1].time);
      oversold.setData([
        { time: t0 as any, value: rsiParams.oversold },
        { time: t1 as any, value: rsiParams.oversold },
      ]);
      overbought.setData([
        { time: t0 as any, value: rsiParams.overbought },
        { time: t1 as any, value: rsiParams.overbought },
      ]);
    }
  }

  syncCrosshairToMain(ctx, sc, s);
  syncTimeScaleToMain(ctx, sc);
  return { chart: sc, series: s, oversoldSeries: oversold, overboughtSeries: overbought };
}

export interface WilliamsResult {
  chart: IChartApi;
  series: ISeriesApi<"Line">;
  oversoldSeries: ISeriesApi<"Line">;
  overboughtSeries: ISeriesApi<"Line">;
}

export function createWilliamsSubChart(
  container: HTMLElement,
  height: number,
  data: Candle[],
  indicatorData: IndicatorDataPoint[] | undefined,
  williamsParams: WilliamsChartParams,
  refData: Array<{ time: any }>,
  refMap: Map<string, ISeriesApi<"Line">>,
  ctx: SubChartSyncContext,
): WilliamsResult | null {
  const sc = createSubChart(container, "#williams-chart", height);
  if (!sc) return null;

  const s = sc.addLineSeries({
    color: INDICATOR_COLORS.williams,
    lineWidth: 2,
    priceLineVisible: false,
  });
  const oversold = sc.addLineSeries({
    color: "rgba(239, 68, 68, 0.5)",
    lineWidth: 1,
    lineStyle: LineStyle.Dashed,
    priceLineVisible: false,
    lastValueVisible: false,
  });
  const overbought = sc.addLineSeries({
    color: "rgba(34, 197, 94, 0.5)",
    lineWidth: 1,
    lineStyle: LineStyle.Dashed,
    priceLineVisible: false,
    lastValueVisible: false,
  });
  addRefSeries(sc, refData, refMap, "williams");
  sc.priceScale("right").applyOptions({ scaleMargins: { top: 0.1, bottom: 0.1 } });

  if (indicatorData && indicatorData.length > 0) {
    const ld: LineData[] = indicatorData
      .filter((x) => x.value !== undefined)
      .map((x) => ({ time: toChartTime(x.time) as any, value: x.value! }));
    s.setData(prepareLineSeriesData(ld, (x) => x.value, getMaxSeriesPoints(container)));
    if (data.length > 0) {
      const t0 = toChartTime(data[0].time);
      const t1 = toChartTime(data[data.length - 1].time);
      oversold.setData([
        { time: t0 as any, value: williamsParams.oversold },
        { time: t1 as any, value: williamsParams.oversold },
      ]);
      overbought.setData([
        { time: t0 as any, value: williamsParams.overbought },
        { time: t1 as any, value: williamsParams.overbought },
      ]);
    }
  }

  syncCrosshairToMain(ctx, sc, s);
  syncTimeScaleToMain(ctx, sc);
  return { chart: sc, series: s, oversoldSeries: oversold, overboughtSeries: overbought };
}

export interface ObvResult {
  chart: IChartApi;
  series: ISeriesApi<"Line">;
}

export function createObvSubChart(
  container: HTMLElement,
  height: number,
  indicatorData: IndicatorDataPoint[] | undefined,
  obvDataRef: { current: IndicatorDataPoint[] | undefined },
  refData: Array<{ time: any }>,
  refMap: Map<string, ISeriesApi<"Line">>,
  ctx: SubChartSyncContext,
): ObvResult | null {
  const sc = createSubChart(container, "#obv-chart", height);
  if (!sc) return null;

  const s = sc.addLineSeries({
    color: INDICATOR_COLORS.obv,
    lineWidth: 2,
    priceLineVisible: false,
    priceFormat: OBV_PRICE_FORMAT,
  });
  addRefSeries(sc, refData, refMap, "obv");
  sc.priceScale("right").applyOptions({ scaleMargins: { top: 0.1, bottom: 0.1 } });

  if (indicatorData && indicatorData.length > 0) {
    const ld: LineData[] = indicatorData
      .filter((x) => x.value !== undefined)
      .map((x) => ({ time: toChartTime(x.time) as any, value: x.value! }));
    s.setData(prepareLineSeriesData(ld, (x) => x.value, getMaxSeriesPoints(container)));
  }
  obvDataRef.current = indicatorData;

  // OBV crosshair sync (nearest-point matching)
  ctx.mainChart.subscribeCrosshairMove((pm) => {
    if (pm.time && s) {
      try {
        let targetTime: any = pm.time;
        const cod = obvDataRef.current;
        if (cod && cod.length > 0) {
          const exact = cod.find((x) => x.time === pm.time);
          if (!exact) {
            const times = cod.map((x) => x.time as number);
            const pt = pm.time as number;
            let ni = 0,
              md = Math.abs(times[0] - pt);
            for (let i = 1; i < times.length; i++) {
              const df = Math.abs(times[i] - pt);
              if (df < md) {
                md = df;
                ni = i;
              }
            }
            targetTime = cod[ni].time as any;
          } else {
            targetTime = exact.time as any;
          }
        }
        sc.setCrosshairPosition(NaN, targetTime, s);
      } catch (e) {
        logger.warn("OBV crosshair sync error:", e);
      }
    } else {
      sc.clearCrosshairPosition();
    }
  });
  sc.subscribeCrosshairMove((pm) => {
    if (pm.time && ctx.mainSeries) {
      try {
        ctx.mainChart.setCrosshairPosition(NaN, pm.time, ctx.mainSeries);
      } catch (e) {
        logger.warn("Main chart crosshair sync error:", e);
      }
    } else {
      ctx.mainChart.clearCrosshairPosition();
    }
  });
  syncTimeScaleToMain(ctx, sc);

  return { chart: sc, series: s };
}

export interface MacdResult {
  chart: IChartApi;
  histogramSeries: ISeriesApi<"Histogram">;
  lineSeries: ISeriesApi<"Line">;
  signalSeries: ISeriesApi<"Line">;
}

export function createMacdSubChart(
  container: HTMLElement,
  height: number,
  indicatorData: IndicatorDataPoint[] | undefined,
  refData: Array<{ time: any }>,
  refMap: Map<string, ISeriesApi<"Line">>,
  ctx: SubChartSyncContext,
  rsiChartRef: { current: IChartApi | null },
  rsiSeriesRef: { current: ISeriesApi<"Line"> | null },
): MacdResult | null {
  const sc = createSubChart(container, "#macd-chart", height);
  if (!sc) return null;

  const hist = sc.addHistogramSeries({
    color: INDICATOR_COLORS.histogram_positive,
    priceLineVisible: false,
  });
  const ml = sc.addLineSeries({
    color: INDICATOR_COLORS.macd,
    lineWidth: 2,
    priceLineVisible: false,
  });
  const sig = sc.addLineSeries({
    color: INDICATOR_COLORS.signal,
    lineWidth: 2,
    priceLineVisible: false,
  });
  addRefSeries(sc, refData, refMap, "macd");

  if (indicatorData && indicatorData.length > 0) {
    const mp = getMaxSeriesPoints(container);
    const hd = indicatorData
      .filter((x) => x.histogram !== undefined)
      .map((x) => ({
        time: toChartTime(x.time) as any,
        value: x.histogram!,
        color:
          x.histogram! >= 0
            ? INDICATOR_COLORS.histogram_positive
            : INDICATOR_COLORS.histogram_negative,
      }));
    hist.setData(prepareLineSeriesData(hd, (x) => x.value, mp));
    const mld = indicatorData
      .filter((x) => x.macd !== undefined)
      .map((x) => ({ time: toChartTime(x.time) as any, value: x.macd! }));
    ml.setData(prepareLineSeriesData(mld, (x) => x.value, mp));
    const sd = indicatorData
      .filter((x) => x.signal !== undefined)
      .map((x) => ({ time: toChartTime(x.time) as any, value: x.signal! }));
    sig.setData(prepareLineSeriesData(sd, (x) => x.value, mp));
  }

  syncCrosshairToMain(ctx, sc, hist);

  // Cross-sync RSI <-> MACD
  if (rsiChartRef.current && rsiSeriesRef.current) {
    const rc = rsiChartRef.current,
      rs = rsiSeriesRef.current;
    sc.subscribeCrosshairMove((pm) => {
      if (pm.time && rs && rc) {
        try {
          rc.setCrosshairPosition(NaN, pm.time, rs);
        } catch {
          /* */
        }
      } else {
        rc?.clearCrosshairPosition();
      }
    });
    rc.subscribeCrosshairMove((pm) => {
      if (pm.time && hist && sc) {
        try {
          sc.setCrosshairPosition(NaN, pm.time, hist);
        } catch {
          /* */
        }
      } else {
        sc?.clearCrosshairPosition();
      }
    });
  }
  syncTimeScaleToMain(ctx, sc);

  return { chart: sc, histogramSeries: hist, lineSeries: ml, signalSeries: sig };
}
