import { useEffect, useRef, useState, useMemo, useCallback } from "react";
import {
  createChart,
  ColorType,
  type IChartApi,
  type ISeriesApi,
  type LineData,
  type LineWidth,
  type UTCTimestamp,
} from "lightweight-charts";
import type { Candle, AssetClass } from "@/types/trading";
import { Loader2 } from "lucide-react";
import { cn, getPriceDecimals } from "@/lib/utils";

const NY_OFFSET_SECONDS = -5 * 60 * 60;

function toLineData(candles: Candle[]): LineData[] {
  return candles.map((c) => ({
    time: (c.time + NY_OFFSET_SECONDS) as UTCTimestamp,
    value: c.close,
  }));
}

function refreshPriceScale(chart: IChartApi) {
  chart.priceScale("right").applyOptions({
    autoScale: true,
    scaleMargins: { top: 0.08, bottom: 0.08 },
  });
}

interface MobileLineChartProps {
  data: Candle[];
  isLoading?: boolean;
  symbol?: string;
  assetClass?: AssetClass;
  className?: string;
}

export function MobileLineChart({ data, isLoading, assetClass, className }: MobileLineChartProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Line"> | null>(null);
  const [mounted, setMounted] = useState(false);

  const priceDecimals = useMemo(() => {
    return getPriceDecimals(data, data.length > 0 ? data[0].close : undefined, assetClass);
  }, [data, assetClass]);

  const isPositive = useMemo(() => {
    if (data.length < 2) return true;
    return data[data.length - 1].close >= data[0].close;
  }, [data]);

  const priceDecimalsRef = useRef(priceDecimals);
  const isPositiveRef = useRef(isPositive);
  const dataRef = useRef(data);
  priceDecimalsRef.current = priceDecimals;
  isPositiveRef.current = isPositive;
  dataRef.current = data;

  useEffect(() => {
    const timer = setTimeout(() => setMounted(true), 50);
    return () => clearTimeout(timer);
  }, []);

  const applyChartSize = useCallback(() => {
    const container = containerRef.current;
    const chart = chartRef.current;
    if (!container || !chart) return;
    const w = container.clientWidth;
    const h = container.clientHeight;
    if (w <= 0 || h <= 0) return;
    chart.applyOptions({ width: w, height: h });
    refreshPriceScale(chart);
  }, []);

  // Single chart instance: create when container has non-zero size (ResizeObserver).
  useEffect(() => {
    if (!mounted || !containerRef.current) return;

    const container = containerRef.current;

    const createIfNeeded = () => {
      if (chartRef.current) {
        applyChartSize();
        return;
      }
      if (container.clientWidth <= 0 || container.clientHeight <= 0) return;

      const pd = priceDecimalsRef.current;
      const pos = isPositiveRef.current;
      const lineColor = pos ? "#22c55e" : "#ef4444";

      const chart = createChart(container, {
        width: container.clientWidth,
        height: container.clientHeight,
        layout: {
          background: { type: ColorType.Solid, color: "transparent" },
          textColor: "#94a3b8",
          fontFamily: "'JetBrains Mono', monospace",
          attributionLogo: false,
        },
        grid: {
          vertLines: { visible: false },
          horzLines: { visible: false },
        },
        crosshair: {
          horzLine: { visible: false, labelVisible: false },
          vertLine: { visible: false, labelVisible: false },
        },
        rightPriceScale: {
          visible: true,
          borderVisible: false,
          autoScale: true,
          scaleMargins: { top: 0.08, bottom: 0.08 },
          minimumWidth: 50,
        },
        timeScale: {
          visible: true,
          borderVisible: false,
          timeVisible: false,
        },
        handleScroll: false,
        handleScale: false,
      });

      const series = chart.addLineSeries({
        color: lineColor,
        lineWidth: 2 as LineWidth,
        priceLineVisible: false,
        lastValueVisible: true,
        crosshairMarkerVisible: false,
        priceFormat: {
          type: "custom" as const,
          formatter: (price: number) => price.toFixed(pd),
          minMove: pd >= 4 ? 0.0001 : 0.01,
        },
      });

      chartRef.current = chart;
      seriesRef.current = series;

      const initial = dataRef.current;
      if (initial.length > 0) {
        series.setData(toLineData(initial));
        chart.timeScale().fitContent();
        refreshPriceScale(chart);
      }
    };

    const onResize = () => {
      requestAnimationFrame(createIfNeeded);
    };

    const resizeObserver = new ResizeObserver(onResize);
    resizeObserver.observe(container);
    window.addEventListener("resize", onResize);
    requestAnimationFrame(createIfNeeded);

    return () => {
      resizeObserver.disconnect();
      window.removeEventListener("resize", onResize);
      chartRef.current?.remove();
      chartRef.current = null;
      seriesRef.current = null;
    };
  }, [mounted, applyChartSize]);

  // Line color and price format without recreating the chart.
  useEffect(() => {
    const series = seriesRef.current;
    if (!series) return;
    const lineColor = isPositive ? "#22c55e" : "#ef4444";
    series.applyOptions({
      color: lineColor,
      priceFormat: {
        type: "custom",
        formatter: (price: number) => price.toFixed(priceDecimals),
        minMove: priceDecimals >= 4 ? 0.0001 : 0.01,
      },
    });
  }, [isPositive, priceDecimals]);

  // Push OHLC data and refit time + price scales.
  useEffect(() => {
    const chart = chartRef.current;
    const series = seriesRef.current;
    if (!chart || !series) return;

    if (data.length === 0) {
      series.setData([]);
      return;
    }

    series.setData(toLineData(data));
    chart.timeScale().fitContent();
    requestAnimationFrame(() => refreshPriceScale(chart));
  }, [data]);

  return (
    <div ref={containerRef} className={cn("relative flex min-h-[120px] w-full flex-1", className)}>
      {isLoading && (
        <div className="absolute inset-0 z-20 flex items-center justify-center rounded-lg bg-background/80 backdrop-blur-[2px]">
          <div className="flex flex-col items-center gap-3">
            <Loader2 className="h-8 w-8 animate-spin text-primary" />
            <span className="font-mono text-sm text-muted-foreground">Loading...</span>
          </div>
        </div>
      )}
    </div>
  );
}
