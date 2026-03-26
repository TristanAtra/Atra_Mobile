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
}

export function IndicatorToggleRow({ activeIndicators, onToggle }: IndicatorToggleRowProps) {
  return (
    <div className="scrollbar-thin relative z-10 flex shrink-0 items-center gap-1.5 overflow-x-auto px-2 py-1.5">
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
  );
}
