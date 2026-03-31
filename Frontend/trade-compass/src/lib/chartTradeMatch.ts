import type { Trade } from "@/types/trading";
import { toChartTime } from "@/lib/chartTime";

export interface ChartBarTradeMatch {
  trade: Trade;
  entryOnBar: boolean;
  exitOnBar: boolean;
}

/**
 * When several trades share the same chart bar (entry and/or exit), pick one deterministically:
 * 1) Prefer a trade whose **entry** maps to this bar over one that only **exits** here.
 * 2) Among ties, prefer the latest `entry_time` (then `id`).
 * 3) If no entry on this bar, among exit-only matches prefer latest `exit_time` (then `id`).
 */
export function matchTradeForChartBar(
  trades: Trade[] | undefined,
  chartTime: number,
): ChartBarTradeMatch | null {
  if (!trades?.length) return null;

  type Candidate = { trade: Trade; entryOnBar: boolean; exitOnBar: boolean };
  const candidates: Candidate[] = [];
  for (const t of trades) {
    const entryOnBar = toChartTime(t.entry_time) === chartTime;
    const exitOnBar = toChartTime(t.exit_time) === chartTime;
    if (entryOnBar || exitOnBar) {
      candidates.push({ trade: t, entryOnBar, exitOnBar });
    }
  }
  if (candidates.length === 0) return null;
  if (candidates.length === 1) {
    const c = candidates[0];
    return { trade: c.trade, entryOnBar: c.entryOnBar, exitOnBar: c.exitOnBar };
  }

  const withEntry = candidates.filter((c) => c.entryOnBar);
  const pool = withEntry.length > 0 ? withEntry : candidates;

  const sorted = [...pool].sort((a, b) => {
    if (withEntry.length > 0) {
      const dt = b.trade.entry_time - a.trade.entry_time;
      if (dt !== 0) return dt;
      return a.trade.id.localeCompare(b.trade.id);
    }
    const dt = b.trade.exit_time - a.trade.exit_time;
    if (dt !== 0) return dt;
    return a.trade.id.localeCompare(b.trade.id);
  });

  const best = sorted[0];
  return {
    trade: best.trade,
    entryOnBar: best.entryOnBar,
    exitOnBar: best.exitOnBar,
  };
}
