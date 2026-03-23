import {
  TrendingUp,
  TrendingDown,
  Target,
  AlertTriangle,
  Award,
  BarChart3,
  ExternalLink,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { BacktestResultSummary } from "@/types/ai";

interface BacktestResultCardProps {
  result: BacktestResultSummary;
  onApply?: () => void;
}

const isFinite = (v: number): boolean => Number.isFinite(v);

const fmtPct = (v: number, digits = 2): string => (isFinite(v) ? `${v.toFixed(digits)}%` : "—");

const fmtSignedPct = (v: number, digits = 2): string =>
  isFinite(v) ? `${v >= 0 ? "+" : ""}${v.toFixed(digits)}%` : "—";

const fmtFixed = (v: number, digits = 2): string => (isFinite(v) ? v.toFixed(digits) : "—");

interface MetricProps {
  label: string;
  value: string;
  icon: React.ElementType;
  variant: "bullish" | "bearish" | "neutral";
}

function Metric({ label, value, icon: Icon, variant }: MetricProps) {
  return (
    <div className="flex items-center gap-1.5">
      <Icon
        className={cn(
          "h-3 w-3 shrink-0",
          variant === "bullish" && "text-bullish",
          variant === "bearish" && "text-bearish",
          variant === "neutral" && "text-muted-foreground",
        )}
      />
      <span className="text-[10px] text-muted-foreground">{label}</span>
      <span
        className={cn(
          "ml-auto font-mono text-[10px] font-medium tabular-nums",
          variant === "bullish" && "text-bullish",
          variant === "bearish" && "text-bearish",
          variant === "neutral" && "text-foreground",
        )}
      >
        {value}
      </span>
    </div>
  );
}

export function BacktestResultCard({ result, onApply }: BacktestResultCardProps) {
  const returnVariant: MetricProps["variant"] = result.total_return >= 0 ? "bullish" : "bearish";
  const winVariant: MetricProps["variant"] = result.win_rate >= 50 ? "bullish" : "neutral";
  const sharpeVariant: MetricProps["variant"] = result.sharpe_ratio >= 1 ? "bullish" : "neutral";
  const pfVariant: MetricProps["variant"] = result.profit_factor >= 1 ? "bullish" : "bearish";

  return (
    <div className="my-1.5 rounded-lg border border-border/40 bg-card/60">
      {result.strategy_description && (
        <div className="border-b border-border/30 px-3 py-1.5">
          <p className="text-[11px] font-medium text-foreground">{result.strategy_description}</p>
        </div>
      )}

      <div className="grid grid-cols-2 gap-x-4 gap-y-1 px-3 py-2">
        <Metric
          label="Return"
          value={fmtSignedPct(result.total_return)}
          icon={result.total_return >= 0 ? TrendingUp : TrendingDown}
          variant={returnVariant}
        />
        <Metric
          label="Win Rate"
          value={fmtPct(result.win_rate, 1)}
          icon={Target}
          variant={winVariant}
        />
        <Metric
          label="Sharpe"
          value={fmtFixed(result.sharpe_ratio)}
          icon={Award}
          variant={sharpeVariant}
        />
        <Metric
          label="Drawdown"
          value={fmtPct(result.max_drawdown)}
          icon={AlertTriangle}
          variant="bearish"
        />
        <Metric
          label="Profit F."
          value={fmtFixed(result.profit_factor)}
          icon={TrendingUp}
          variant={pfVariant}
        />
        <Metric
          label="Trades"
          value={result.total_trades.toString()}
          icon={BarChart3}
          variant="neutral"
        />
      </div>

      {onApply && (
        <div className="border-t border-border/30 px-3 py-1.5">
          <Button
            variant="outline"
            size="sm"
            onClick={onApply}
            className="h-6 w-full gap-1.5 text-[10px]"
          >
            <ExternalLink className="h-3 w-3" />
            Apply to Chart & Strategy Lab
          </Button>
        </div>
      )}
    </div>
  );
}
