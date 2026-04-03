// DOM-based horizontal crosshair overlay and crosshair-move handler for the main chart.
// Extracted from useChartCreation.ts.

import type { IChartApi, ISeriesApi, CandlestickData, LineData } from "lightweight-charts";
import { matchTradeForChartBarFromIndex } from "@/lib/chartTradeMatch";
import type { ChartBarTradeIndex } from "@/lib/chartTradeMatch";
import { type HoveredCandleInfo, hoveredCandlePanelEqual } from "./chartDataUtils";

export interface CrosshairOverlayCleanup {
  destroy: () => void;
}

/**
 * Attach DOM-based horizontal crosshair elements to the main chart container.
 * Returns a cleanup object whose `destroy()` method removes all listeners/elements.
 */
export function attachCrosshairOverlay(
  mainChartContainer: HTMLElement,
  mainSeries: ISeriesApi<"Candlestick"> | ISeriesApi<"Bar"> | ISeriesApi<"Line">,
  priceDecimals: number,
): CrosshairOverlayCleanup {
  const horzLineEl = document.createElement("div");
  horzLineEl.style.cssText =
    "position:absolute;left:0;right:70px;height:0;border-top:1px dashed #6b7280;pointer-events:none;display:none;z-index:4";
  mainChartContainer.appendChild(horzLineEl);

  const priceLabelEl = document.createElement("div");
  priceLabelEl.style.cssText =
    "position:absolute;right:0;width:69px;transform:translateY(-50%);background:#faf7f2;color:#1a1a1a;font-family:'JetBrains Mono',monospace;font-size:11px;padding:2px 4px;text-align:center;border:1px solid #e5e2dc;border-radius:2px;pointer-events:none;display:none;z-index:5";
  mainChartContainer.appendChild(priceLabelEl);

  const updateCrosshairPos = (y: number) => {
    horzLineEl.style.top = `${y}px`;
    horzLineEl.style.display = "block";
    try {
      const price = mainSeries.coordinateToPrice(y);
      if (price !== null && Number.isFinite(price as number)) {
        priceLabelEl.textContent = (price as number).toFixed(priceDecimals);
        priceLabelEl.style.top = `${y}px`;
        priceLabelEl.style.display = "block";
      } else {
        priceLabelEl.style.display = "none";
      }
    } catch {
      priceLabelEl.style.display = "none";
    }
  };

  const hideCH = () => {
    horzLineEl.style.display = "none";
    priceLabelEl.style.display = "none";
  };

  const onMM = (e: MouseEvent) => {
    updateCrosshairPos(e.clientY - mainChartContainer.getBoundingClientRect().top);
  };
  const onTM = (e: TouchEvent) => {
    if (e.touches.length === 1)
      updateCrosshairPos(e.touches[0].clientY - mainChartContainer.getBoundingClientRect().top);
  };

  mainChartContainer.addEventListener("mousemove", onMM);
  mainChartContainer.addEventListener("mouseleave", hideCH);
  mainChartContainer.addEventListener("touchmove", onTM, { passive: true });
  mainChartContainer.addEventListener("touchend", hideCH);

  return {
    destroy() {
      mainChartContainer.removeEventListener("mousemove", onMM);
      mainChartContainer.removeEventListener("mouseleave", hideCH);
      mainChartContainer.removeEventListener("touchmove", onTM);
      mainChartContainer.removeEventListener("touchend", hideCH);
      horzLineEl.remove();
      priceLabelEl.remove();
    },
  };
}

/**
 * Subscribe to the main chart's crosshair move events and update the hovered candle
 * state. This drives the OHLC panel overlay.
 */
export function subscribeCrosshairHover(
  chart: IChartApi,
  mainSeries: ISeriesApi<"Candlestick"> | ISeriesApi<"Bar"> | ISeriesApi<"Line">,
  tradeIndexRef: { current: ChartBarTradeIndex },
  lastHoveredPanelRef: { current: HoveredCandleInfo | null },
  setHoveredCandle: (value: React.SetStateAction<HoveredCandleInfo | null>) => void,
): void {
  chart.subscribeCrosshairMove((param) => {
    if (!param.time || !param.point || param.point.x < 0 || param.point.y < 0) {
      if (hoveredCandlePanelEqual(lastHoveredPanelRef.current, null)) return;
      lastHoveredPanelRef.current = null;
      setHoveredCandle(null);
      return;
    }
    const seriesData = param.seriesData.get(mainSeries);
    if (!seriesData) return;
    const chartTime = param.time as number;
    const match = matchTradeForChartBarFromIndex(tradeIndexRef.current, chartTime);
    if ("open" in seriesData) {
      const cd = seriesData as CandlestickData;
      const next: HoveredCandleInfo = {
        time: chartTime,
        open: cd.open,
        high: cd.high,
        low: cd.low,
        close: cd.close,
        entryPrice: match?.entryOnBar ? match.trade.entry_price : undefined,
        exitPrice: match?.exitOnBar ? match.trade.exit_price : undefined,
        tradeType: match?.trade.type,
      };
      if (hoveredCandlePanelEqual(lastHoveredPanelRef.current, next)) return;
      lastHoveredPanelRef.current = next;
      setHoveredCandle(next);
    } else if ("value" in seriesData) {
      const price = (seriesData as LineData).value;
      const next: HoveredCandleInfo = {
        time: chartTime,
        open: price,
        high: price,
        low: price,
        close: price,
        entryPrice: match?.entryOnBar ? match.trade.entry_price : undefined,
        exitPrice: match?.exitOnBar ? match.trade.exit_price : undefined,
        tradeType: match?.trade.type,
      };
      if (hoveredCandlePanelEqual(lastHoveredPanelRef.current, next)) return;
      lastHoveredPanelRef.current = next;
      setHoveredCandle(next);
    }
  });
}
