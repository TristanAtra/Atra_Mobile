import { forwardRef } from "react";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { getPriceDecimals } from "@/lib/utils";
import { type BacktestResult, type AssetClass } from "@/types/trading";
import { cn } from "@/lib/utils";
import { TrendingUp, TrendingDown, BarChart3, Target, Award, AlertTriangle } from "lucide-react";

export interface BacktestResultsProps {
  result: BacktestResult | null;
  symbol: string;
  assetClass: AssetClass;
}

const isFiniteNumber = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

const formatFixed = (v: unknown, digits = 2) => (isFiniteNumber(v) ? v.toFixed(digits) : "—");

const formatPct = (v: unknown, digits = 2) => (isFiniteNumber(v) ? `${v.toFixed(digits)}%` : "—");

const formatSignedPct = (v: unknown, digits = 2) =>
  isFiniteNumber(v) ? `${v >= 0 ? "+" : ""}${v.toFixed(digits)}%` : "—";

const formatSignedFixed = (v: unknown, digits = 2) =>
  isFiniteNumber(v) ? `${v >= 0 ? "+" : ""}${v.toFixed(digits)}` : "—";

const sizeLabel = (assetClass: AssetClass) =>
  assetClass === "forex" ? "Lots" : assetClass === "stock" ? "Shares" : "Units";

interface MetricCardProps {
  label: string;
  value: string;
  icon: React.ElementType;
  variant: "bullish" | "bearish" | "neutral";
}

const MetricCard = forwardRef<HTMLDivElement, MetricCardProps>(
  ({ label, value, icon: Icon, variant }, ref) => {
    const words = label.split(/\s+/).filter(Boolean);
    return (
      <div
        ref={ref}
        className="metric-card flex min-w-[calc(33%-0.25rem)] flex-1 flex-col rounded border border-border/30 bg-muted/20 px-1.5 py-1"
      >
        <div className="mb-0.5 flex w-full items-start gap-0.5">
          <Icon
            className={cn(
              "mt-0.5 h-2.5 w-2.5 flex-shrink-0 shrink-0",
              variant === "bullish" && "text-bullish",
              variant === "bearish" && "text-bearish",
              variant === "neutral" && "text-muted-foreground",
            )}
          />
          <div className="flex min-w-0 flex-1 flex-col leading-tight">
            {words.map((word, i) => (
              <span key={i} className="text-[10px] uppercase tracking-wide text-muted-foreground">
                {word}
              </span>
            ))}
          </div>
        </div>
        <span
          className={cn(
            "w-full text-left font-mono text-[10px] font-medium tabular-nums leading-tight",
            variant === "bullish" && "text-bullish",
            variant === "bearish" && "text-bearish",
            variant === "neutral" && "text-foreground",
          )}
        >
          {value}
        </span>
      </div>
    );
  },
);
MetricCard.displayName = "MetricCard";

export function BacktestResults({ result, symbol, assetClass }: BacktestResultsProps) {
  const label = sizeLabel(assetClass);

  if (!result) {
    return (
      <div className="flex items-center justify-center border-t border-border/50 p-4 text-muted-foreground">
        <div className="text-center">
          <BarChart3 className="mx-auto mb-2 h-8 w-8 opacity-30" />
          <p className="text-xs">Run a backtest from Strategy Lab to see results here</p>
        </div>
      </div>
    );
  }

  return (
    <div className="mt-2 space-y-3 rounded-lg border border-t border-border/30 border-border/50 bg-secondary/20 p-4">
      {/* Metrics — wraps into 2 rows on narrow panels */}
      <div className="flex w-full flex-row flex-wrap gap-1.5">
        <MetricCard
          label="Total Return"
          value={formatSignedPct(result.total_return, 2)}
          icon={
            isFiniteNumber(result.total_return) && result.total_return >= 0
              ? TrendingUp
              : TrendingDown
          }
          variant={
            isFiniteNumber(result.total_return)
              ? result.total_return >= 0
                ? "bullish"
                : "bearish"
              : "neutral"
          }
        />
        <MetricCard
          label="Win Rate"
          value={formatPct(result.win_rate, 1)}
          icon={Target}
          variant={isFiniteNumber(result.win_rate) && result.win_rate >= 50 ? "bullish" : "neutral"}
        />
        <MetricCard
          label="Max Drawdown"
          value={formatPct(result.max_drawdown, 2)}
          icon={AlertTriangle}
          variant="bearish"
        />
        <MetricCard
          label="Sharpe Ratio"
          value={formatFixed(result.sharpe_ratio, 2)}
          icon={Award}
          variant={
            isFiniteNumber(result.sharpe_ratio) && result.sharpe_ratio >= 1 ? "bullish" : "neutral"
          }
        />
        <MetricCard
          label="Total Trades"
          value={isFiniteNumber(result.total_trades) ? result.total_trades.toString() : "—"}
          icon={BarChart3}
          variant="neutral"
        />
        <MetricCard
          label="Profit Factor"
          value={formatFixed(result.profit_factor, 2)}
          icon={TrendingUp}
          variant={
            isFiniteNumber(result.profit_factor)
              ? result.profit_factor >= 1
                ? "bullish"
                : "bearish"
              : "neutral"
          }
        />
      </div>

      {/* Trades Table */}
      <div className="scrollbar-thin max-h-48 overflow-auto rounded-lg border border-border/30">
        <Table className="w-full min-w-[28rem]">
          <colgroup>
            <col />
            <col className="w-14" />
            <col className="w-16" />
            <col className="w-20" />
            <col className="w-20" />
            <col className="w-16" />
            <col className="w-14" />
          </colgroup>
          <TableHeader>
            <TableRow className="border-border/30 hover:bg-transparent">
              <TableHead className="whitespace-nowrap px-2 py-2 text-left align-middle font-mono text-[10px] font-medium">
                Entry
              </TableHead>
              <TableHead className="whitespace-nowrap px-2 py-2 text-left align-middle font-mono text-[10px] font-medium">
                Type
              </TableHead>
              <TableHead className="whitespace-nowrap px-2 py-2 text-right align-middle font-mono text-[10px] font-medium">{`Size (${label})`}</TableHead>
              <TableHead className="whitespace-nowrap px-2 py-2 text-right align-middle font-mono text-[10px] font-medium">
                Entry $
              </TableHead>
              <TableHead className="whitespace-nowrap px-2 py-2 text-right align-middle font-mono text-[10px] font-medium">
                Exit $
              </TableHead>
              <TableHead className="whitespace-nowrap px-2 py-2 text-right align-middle font-mono text-[10px] font-medium">
                PnL
              </TableHead>
              <TableHead className="whitespace-nowrap px-2 py-2 text-right align-middle font-mono text-[10px] font-medium">
                %
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {[...(result.trades ?? [])]
              .sort((a, b) => b.entry_time - a.entry_time)
              .map((trade) => {
                const sizeValue = assetClass === "forex" ? trade.size / 100000 : trade.size;
                const pnlPercent = isFiniteNumber(trade.pnl_percent)
                  ? trade.pnl_percent
                  : trade.pnl_pct;
                const sizeDecimals = assetClass === "forex" ? 2 : 0;
                const pnlDecimals = assetClass === "forex" ? 2 : 0;
                const pctDecimals = assetClass === "forex" ? 2 : 1;
                const priceDecimals =
                  assetClass === "forex"
                    ? getPriceDecimals(undefined, trade.entry_price, assetClass)
                    : 2;

                return (
                  <TableRow key={trade.id} className="border-border/30">
                    <TableCell className="px-2 py-1.5 text-left align-middle font-mono text-[10px] text-muted-foreground">
                      {new Date(trade.entry_time * 1000).toLocaleDateString()}
                    </TableCell>
                    <TableCell className="px-2 py-1.5 align-middle">
                      <span
                        className={cn(
                          "inline-block rounded px-1.5 py-0.5 font-mono text-[10px]",
                          trade.type === "LONG"
                            ? "bg-bullish/20 text-bullish"
                            : "bg-bearish/20 text-bearish",
                        )}
                      >
                        {trade.type}
                      </span>
                    </TableCell>
                    <TableCell className="px-2 py-1.5 text-right align-middle font-mono text-[10px] tabular-nums">
                      {formatFixed(sizeValue, sizeDecimals)}
                    </TableCell>
                    <TableCell className="px-2 py-1.5 text-right align-middle font-mono text-[10px] tabular-nums">
                      {formatFixed(trade.entry_price, priceDecimals)}
                    </TableCell>
                    <TableCell className="px-2 py-1.5 text-right align-middle font-mono text-[10px] tabular-nums">
                      {formatFixed(trade.exit_price, priceDecimals)}
                    </TableCell>
                    <TableCell
                      className={cn(
                        "px-2 py-1.5 text-right align-middle font-mono text-[10px] font-medium tabular-nums",
                        isFiniteNumber(trade.pnl)
                          ? trade.pnl >= 0
                            ? "text-bullish"
                            : "text-bearish"
                          : "text-muted-foreground",
                      )}
                    >
                      {formatSignedFixed(trade.pnl, pnlDecimals)}
                    </TableCell>
                    <TableCell
                      className={cn(
                        "px-2 py-1.5 text-right align-middle font-mono text-[10px] font-medium tabular-nums",
                        isFiniteNumber(pnlPercent)
                          ? pnlPercent >= 0
                            ? "text-bullish"
                            : "text-bearish"
                          : "text-muted-foreground",
                      )}
                    >
                      {formatSignedPct(pnlPercent, pctDecimals)}
                    </TableCell>
                  </TableRow>
                );
              })}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}
