import { TIMEFRAMES_VISIBLE } from "@/types/trading";
import { cn } from "@/lib/utils";

interface TimeframePillsProps {
  timeframe: string;
  onTimeframeChange: (tf: string) => void;
}

export function TimeframePills({ timeframe, onTimeframeChange }: TimeframePillsProps) {
  return (
    <div className="scrollbar-thin flex shrink-0 items-center gap-1.5 overflow-x-auto px-2 py-1.5">
      {TIMEFRAMES_VISIBLE.map((tf) => (
        <button
          key={tf.value}
          type="button"
          onClick={() => onTimeframeChange(tf.value)}
          className={cn(
            "shrink-0 rounded-full px-3.5 py-1.5 font-mono text-[11px] font-medium transition-colors",
            timeframe === tf.value
              ? "bg-primary text-primary-foreground"
              : "bg-secondary/60 text-muted-foreground active:bg-secondary",
          )}
        >
          {tf.label}
        </button>
      ))}
    </div>
  );
}
