// JSX panels for indicator sub-charts (ATR, RSI, Williams, OBV, MACD).
// Each panel renders a container div for lightweight-charts to mount into,
// plus a label overlay showing the indicator name and parameters.
// Extracted from TradingChart.tsx.

import type { RsiChartParams, MacdChartParams, WilliamsChartParams } from "@/types/trading";

interface IndicatorSubChartPanelsProps {
  showAtr: boolean;
  showRsi: boolean;
  showWilliams: boolean;
  showObv: boolean;
  showMacd: boolean;
  compact: boolean;
  atrParams: { period: number };
  rsiParams: RsiChartParams;
  williamsParams: WilliamsChartParams;
  macdParams: MacdChartParams;
}

/**
 * Renders the container divs + label overlays for each active indicator sub-chart.
 * The actual chart instances are created imperatively by useChartCreation.
 */
export function IndicatorSubChartPanels({
  showAtr,
  showRsi,
  showWilliams,
  showObv,
  showMacd,
  compact,
  atrParams,
  rsiParams,
  williamsParams,
  macdParams,
}: IndicatorSubChartPanelsProps) {
  return (
    <>
      {showAtr && (
        <div className="relative">
          <div id="atr-chart" style={{ height: compact ? 80 : 120 }} />
          <div className="pointer-events-none absolute left-2 top-1 z-10 font-mono text-[10px] text-muted-foreground">
            ATR ({atrParams.period})
          </div>
        </div>
      )}
      {showRsi && (
        <div className="relative">
          <div id="rsi-chart" style={{ height: compact ? 80 : 120 }} />
          <div className="pointer-events-none absolute left-2 top-1 z-10 font-mono text-[10px] text-muted-foreground">
            RSI ({rsiParams.period})
          </div>
        </div>
      )}
      {showWilliams && (
        <div className="relative">
          <div id="williams-chart" style={{ height: compact ? 80 : 120 }} />
          <div className="pointer-events-none absolute left-2 top-1 z-10 font-mono text-[10px] text-muted-foreground">
            Williams %R ({williamsParams.period})
          </div>
        </div>
      )}
      {showObv && (
        <div className="relative">
          <div id="obv-chart" style={{ height: compact ? 80 : 120 }} />
          <div className="pointer-events-none absolute left-2 top-1 z-10 font-mono text-[10px] text-muted-foreground">
            OBV
          </div>
        </div>
      )}
      {showMacd && (
        <div className="relative">
          <div id="macd-chart" style={{ height: compact ? 100 : 150 }} />
          <div className="pointer-events-none absolute left-2 top-1 z-10 font-mono text-[10px] text-muted-foreground">
            MACD ({macdParams.fast}, {macdParams.slow}, {macdParams.signal})
          </div>
        </div>
      )}
    </>
  );
}
