import { TrendingUp, TrendingDown, Activity } from "lucide-react";
import { cn, getPriceDecimals } from "@/lib/utils";
import type { Candle } from "@/types/trading";

interface PriceHeaderProps {
  symbol: string;
  candles: Candle[];
  assetClass?: "forex" | "stock" | "crypto";
}

export function PriceHeader({ symbol, candles, assetClass }: PriceHeaderProps) {
  if (candles.length === 0) return null;

  const latest = candles[candles.length - 1];
  const previous = candles.length > 1 ? candles[candles.length - 2] : latest;
  const change = latest.close - previous.close;
  const changePercent = (change / previous.close) * 100;
  const isPositive = change >= 0;

  const high24h = Math.max(...candles.slice(-24).map((c) => c.high));
  const low24h = Math.min(...candles.slice(-24).map((c) => c.low));
  const volume24h = candles.slice(-24).reduce((sum, c) => sum + (c.volume || 0), 0);

  // Calculate price decimals for formatting
  const priceDecimals = getPriceDecimals(candles, latest.close, assetClass);

  return (
    <div className="glass-panel flex items-center gap-6 rounded-lg px-4 py-3">
      {/* Symbol & Price */}
      <div className="flex items-center gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight">{symbol}</h1>
        </div>
        <div className="flex items-baseline gap-3">
          <span className="font-mono text-2xl font-semibold">
            $
            {latest.close.toLocaleString(undefined, {
              minimumFractionDigits: priceDecimals,
              maximumFractionDigits: priceDecimals,
            })}
          </span>
          <div
            className={cn(
              "flex items-center gap-1 rounded px-2 py-1 font-mono text-sm font-medium",
              isPositive ? "bg-bullish/20 text-bullish" : "bg-bearish/20 text-bearish",
            )}
          >
            {isPositive ? <TrendingUp className="h-3 w-3" /> : <TrendingDown className="h-3 w-3" />}
            {isPositive ? "+" : ""}
            {changePercent.toFixed(2)}%
          </div>
        </div>
      </div>

      {/* Stats */}
      <div className="flex items-center gap-6 border-l border-border/50 pl-6">
        <StatItem
          label="24h High"
          value={`$${high24h.toLocaleString(undefined, { minimumFractionDigits: priceDecimals, maximumFractionDigits: priceDecimals })}`}
        />
        <StatItem
          label="24h Low"
          value={`$${low24h.toLocaleString(undefined, { minimumFractionDigits: priceDecimals, maximumFractionDigits: priceDecimals })}`}
        />
        <StatItem
          label="24h Volume"
          value={
            volume24h > 1e6 ? `$${(volume24h / 1e6).toFixed(2)}M` : `$${volume24h.toLocaleString()}`
          }
          icon={<Activity className="h-3 w-3 text-primary" />}
        />
      </div>
    </div>
  );
}

function StatItem({
  label,
  value,
  icon,
}: {
  label: string;
  value: string;
  icon?: React.ReactNode;
}) {
  return (
    <div className="text-right">
      <div className="flex items-center justify-end gap-1 text-[10px] uppercase tracking-wider text-muted-foreground">
        {icon}
        {label}
      </div>
      <div className="font-mono text-sm font-medium">{value}</div>
    </div>
  );
}
