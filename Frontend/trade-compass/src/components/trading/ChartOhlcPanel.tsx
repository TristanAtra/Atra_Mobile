import type { ChartType } from "@/types/trading";
import { isDisplayablePrice } from "@/lib/chartDisplay";
import type { HoveredCandleInfo } from "./chartDataUtils";

interface ChartOhlcPanelProps {
  hoveredCandle: HoveredCandleInfo;
  priceDecimals: number;
  chartType: ChartType;
}

/**
 * Overlay panel that shows O/H/L/C values (or just Price for line charts)
 * plus trade entry/exit prices when the crosshair hovers over a candle.
 */
export function ChartOhlcPanel({ hoveredCandle, priceDecimals, chartType }: ChartOhlcPanelProps) {
  return (
    <div className="pointer-events-none absolute left-2 top-2 z-10 flex flex-wrap gap-x-3 gap-y-0.5 rounded border border-border/50 bg-card/90 px-2 py-1 font-mono text-xs backdrop-blur-sm sm:gap-x-4 sm:px-3 sm:py-1.5">
      {chartType === "line" ? (
        <span>
          <span className="text-muted-foreground">Price:</span>{" "}
          <span className="text-foreground">{hoveredCandle.close.toFixed(priceDecimals)}</span>
        </span>
      ) : (
        <>
          <span>
            <span className="text-muted-foreground">O:</span>{" "}
            <span className="text-foreground">{hoveredCandle.open.toFixed(priceDecimals)}</span>
          </span>
          <span>
            <span className="text-muted-foreground">H:</span>{" "}
            <span className="text-green-400">{hoveredCandle.high.toFixed(priceDecimals)}</span>
          </span>
          <span>
            <span className="text-muted-foreground">L:</span>{" "}
            <span className="text-red-400">{hoveredCandle.low.toFixed(priceDecimals)}</span>
          </span>
          <span>
            <span className="text-muted-foreground">C:</span>{" "}
            <span className="text-foreground">{hoveredCandle.close.toFixed(priceDecimals)}</span>
          </span>
        </>
      )}

      {/* Trade Entry/Exit if present */}
      {isDisplayablePrice(hoveredCandle.entryPrice) && (
        <span className="border-l border-border/50 pl-4">
          <span className="text-muted-foreground">Entry:</span>{" "}
          <span className={hoveredCandle.tradeType === "LONG" ? "text-green-400" : "text-red-400"}>
            {hoveredCandle.entryPrice.toFixed(priceDecimals)}
          </span>
        </span>
      )}
      {isDisplayablePrice(hoveredCandle.exitPrice) && (
        <span>
          <span className="text-muted-foreground">Exit:</span>{" "}
          <span className="text-yellow-400">{hoveredCandle.exitPrice.toFixed(priceDecimals)}</span>
        </span>
      )}
    </div>
  );
}
