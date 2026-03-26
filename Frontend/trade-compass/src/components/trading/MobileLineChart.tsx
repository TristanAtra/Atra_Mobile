import { useEffect, useRef, useState, useMemo } from "react";
import {
  createChart,
  ColorType,
  type IChartApi,
  type ISeriesApi,
  type LineData,
  type LineWidth,
} from "lightweight-charts";
import type { Candle, AssetClass } from "@/types/trading";
import { Loader2 } from "lucide-react";
import { cn, getPriceDecimals } from "@/lib/utils";

const NY_OFFSET_SECONDS = -5 * 60 * 60;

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

  useEffect(() => {
    const timer = setTimeout(() => setMounted(true), 50);
    return () => clearTimeout(timer);
  }, []);

  useEffect(() => {
    if (!mounted || !containerRef.current) return;

    const container = containerRef.current;

    if (chartRef.current) {
      chartRef.current.remove();
      chartRef.current = null;
      seriesRef.current = null;
    }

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
        scaleMargins: { top: 0.1, bottom: 0.1 },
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

    const lineColor = isPositive ? "#22c55e" : "#ef4444";

    const series = chart.addLineSeries({
      color: lineColor,
      lineWidth: 2 as LineWidth,
      priceLineVisible: false,
      lastValueVisible: true,
      crosshairMarkerVisible: false,
      priceFormat: {
        type: "custom" as const,
        formatter: (price: number) => price.toFixed(priceDecimals),
        minMove: priceDecimals >= 4 ? 0.0001 : 0.01,
      },
    });

    chartRef.current = chart;
    seriesRef.current = series;

    if (data.length > 0) {
      const lineData: LineData[] = data.map((c) => ({
        time: (c.time + NY_OFFSET_SECONDS) as any,
        value: c.close,
      }));
      series.setData(lineData);
      chart.timeScale().fitContent();
    }

    const handleResize = () => {
      if (!containerRef.current || !chartRef.current) return;
      chartRef.current.applyOptions({
        width: containerRef.current.clientWidth,
        height: containerRef.current.clientHeight,
      });
    };

    const resizeObserver = new ResizeObserver(() => {
      requestAnimationFrame(handleResize);
    });
    resizeObserver.observe(container);
    window.addEventListener("resize", handleResize);

    return () => {
      resizeObserver.disconnect();
      window.removeEventListener("resize", handleResize);
      chartRef.current?.remove();
      chartRef.current = null;
      seriesRef.current = null;
    };
  }, [mounted, isPositive, priceDecimals]);

  useEffect(() => {
    if (!seriesRef.current || !chartRef.current || data.length === 0) return;

    const lineData: LineData[] = data.map((c) => ({
      time: (c.time + NY_OFFSET_SECONDS) as any,
      value: c.close,
    }));
    seriesRef.current.setData(lineData);
    chartRef.current.timeScale().fitContent();
  }, [data]);

  return (
    <div ref={containerRef} className={cn("relative flex w-full flex-1", className)}>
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
