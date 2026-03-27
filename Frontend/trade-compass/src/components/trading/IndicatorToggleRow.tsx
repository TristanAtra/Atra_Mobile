import type { IndicatorType } from "@/types/trading";
import { cn } from "@/lib/utils";

const INDICATOR_OPTIONS: { value: IndicatorType; label: string }[] = [
  { value: "sma", label: "MA" },
  { value: "ema", label: "EMA" },
  { value: "rsi", label: "RSI" },
  { value: "macd", label: "MACD" },
  { value: "bollinger", label: "BOLL" },
  { value: "atr", label: "ATR" },
  { value: "donchian", label: "DC" },
  { value: "williams", label: "W%R" },
  { value: "obv", label: "OBV" },
];

interface IndicatorToggleRowProps {
  activeIndicators: IndicatorType[];
  onToggle: (indicator: IndicatorType) => void;
  /** Short heading above the pills (e.g. mobile: "Overlays") */
  label?: string;
  /** One line under the row: set expectations (full chart vs preview, Strategy Lab) */
  hint?: string;
  className?: string;
}

export function IndicatorToggleRow({
  activeIndicators,
  onToggle,
  label,
  hint,
  className,
}: IndicatorToggleRowProps) {
  const hintId = hint ? "indicator-toggle-hint" : undefined;

  return (
    <div
      className={cn(
        "relative z-10 shrink-0 border-t border-border/40 bg-card/30 px-2 py-1",
        className,
      )}
    >
      {label != null && label !== "" && (
        <p className="mb-1 text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
          {label}
        </p>
      )}
      <div
        className="scrollbar-thin flex items-center gap-1.5 overflow-x-auto pb-0.5"
        role="group"
        aria-label="Chart indicator overlays"
        aria-describedby={hintId}
      >
        {INDICATOR_OPTIONS.map((ind) => {
          const isActive = activeIndicators.includes(ind.value);
          return (
            <button
              key={ind.value}
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onToggle(ind.value);
              }}
              className={cn(
                "shrink-0 rounded-full px-3 py-1.5 font-mono text-[10px] font-medium transition-colors",
                isActive
                  ? "bg-primary/20 text-primary ring-1 ring-primary/40"
                  : "bg-secondary/60 text-muted-foreground active:bg-secondary",
              )}
            >
              {ind.label}
            </button>
          );
        })}
      </div>
      {hint != null && hint !== "" && (
        <p id={hintId} className="pt-1 text-[9px] leading-snug text-muted-foreground">
          {hint}
        </p>
      )}
    </div>
  );
}
