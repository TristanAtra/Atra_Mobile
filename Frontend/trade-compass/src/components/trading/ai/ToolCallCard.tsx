import { Wrench, CheckCircle2, XCircle, ChevronDown } from "lucide-react";
import { useState } from "react";
import { cn } from "@/lib/utils";
import type { AgentToolCallInfo } from "@/types/ai";

interface ToolCallCardProps {
  toolCall: AgentToolCallInfo;
}

const TOOL_LABELS: Record<string, string> = {
  get_market_context: "Fetching market data",
  get_news: "Fetching latest news",
  run_backtest: "Running backtest",
  run_multi_indicator_backtest: "Running multi-indicator backtest",
  list_strategies: "Listing strategies",
  compare_results: "Comparing results",
};

function formatArgValue(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function formatArgKey(key: string): string {
  return key.replace(/_/g, " ");
}

export function ToolCallCard({ toolCall }: ToolCallCardProps) {
  const [expanded, setExpanded] = useState(false);
  const label = TOOL_LABELS[toolCall.tool_name] ?? toolCall.tool_name;
  const argEntries = Object.entries(toolCall.arguments);

  return (
    <div
      className={cn(
        "my-1 rounded-md border px-2.5 py-1.5",
        toolCall.success
          ? "border-border/30 bg-muted/20"
          : "border-destructive/30 bg-destructive/5",
      )}
    >
      <button
        type="button"
        onClick={() => setExpanded((p) => !p)}
        className="flex w-full items-center gap-1.5 text-left"
      >
        <Wrench className="h-3 w-3 shrink-0 text-muted-foreground" />
        <span className="flex-1 text-[11px] text-muted-foreground">{label}</span>
        {toolCall.success ? (
          <CheckCircle2 className="h-3 w-3 shrink-0 text-bullish" />
        ) : (
          <XCircle className="h-3 w-3 shrink-0 text-destructive" />
        )}
        {argEntries.length > 0 && (
          <ChevronDown
            className={cn(
              "h-3 w-3 shrink-0 text-muted-foreground transition-transform",
              expanded && "rotate-180",
            )}
          />
        )}
      </button>

      {expanded && argEntries.length > 0 && (
        <div className="mt-1.5 space-y-0.5 border-t border-border/20 pt-1.5">
          {argEntries.map(([key, val]) => (
            <div key={key} className="flex items-baseline gap-1.5">
              <span className="text-[10px] capitalize text-muted-foreground/70">
                {formatArgKey(key)}
              </span>
              <span className="ml-auto max-w-[60%] truncate text-right font-mono text-[10px] text-foreground">
                {formatArgValue(val)}
              </span>
            </div>
          ))}
          {toolCall.error && <p className="mt-1 text-[10px] text-destructive">{toolCall.error}</p>}
        </div>
      )}
    </div>
  );
}
