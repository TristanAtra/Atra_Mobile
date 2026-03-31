import type { Trade } from "@/types/trading";
import { toChartTime } from "@/lib/chartTime";

export interface ChartBarTradeMatch {
  trade: Trade;
  entryOnBar: boolean;
  exitOnBar: boolean;
}

type Candidate = { trade: Trade; entryOnBar: boolean; exitOnBar: boolean };

/**
 * Precomputed per-trade chart times for O(1) bar lookup (see {@link buildChartBarTradeIndex}).
 */
export interface TradeChartTimes {
  trade: Trade;
  entryChartTime: number;
  exitChartTime: number;
}

/**
 * Maps chart bar time → trades whose entry and/or exit falls on that bar (by API unix → toChartTime).
 * Used by the crosshair path to avoid scanning all trades on every pointer move.
 */
export interface ChartBarTradeIndex {
  byEntryChartTime: Map<number, TradeChartTimes[]>;
  byExitChartTime: Map<number, TradeChartTimes[]>;
}

function pushGrouped(map: Map<number, TradeChartTimes[]>, key: number, row: TradeChartTimes): void {
  const list = map.get(key);
  if (list) {
    list.push(row);
  } else {
    map.set(key, [row]);
  }
}

/**
 * Builds an index from trades once; call when the `trades` array changes.
 * Tie-breaking for overlapping trades is unchanged — see {@link matchTradeForChartBarFromIndex}.
 */
export function buildChartBarTradeIndex(trades: Trade[] | undefined): ChartBarTradeIndex {
  const byEntryChartTime = new Map<number, TradeChartTimes[]>();
  const byExitChartTime = new Map<number, TradeChartTimes[]>();
  if (!trades?.length) {
    return { byEntryChartTime, byExitChartTime };
  }
  for (const t of trades) {
    const entryChartTime = toChartTime(t.entry_time);
    const exitChartTime = toChartTime(t.exit_time);
    const row: TradeChartTimes = { trade: t, entryChartTime, exitChartTime };
    pushGrouped(byEntryChartTime, entryChartTime, row);
    pushGrouped(byExitChartTime, exitChartTime, row);
  }
  return { byEntryChartTime, byExitChartTime };
}

/**
 * When several trades share the same chart bar (entry and/or exit), pick one deterministically:
 * 1) Prefer a trade whose **entry** maps to this bar over one that only **exits** here.
 * 2) Among ties, prefer the latest `entry_time` (then `id`).
 * 3) If no entry on this bar, among exit-only matches prefer latest `exit_time` (then `id`).
 */
function resolveChartBarTradeMatch(candidates: Candidate[]): ChartBarTradeMatch | null {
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

/**
 * Match using a pre-built index — O(k) where k is trades touching this bar, not O(n).
 */
export function matchTradeForChartBarFromIndex(
  index: ChartBarTradeIndex,
  chartTime: number,
): ChartBarTradeMatch | null {
  const atEntry = index.byEntryChartTime.get(chartTime);
  const atExit = index.byExitChartTime.get(chartTime);
  if ((!atEntry || atEntry.length === 0) && (!atExit || atExit.length === 0)) {
    return null;
  }

  const merged = new Map<string, TradeChartTimes>();
  for (const row of atEntry ?? []) {
    merged.set(row.trade.id, row);
  }
  for (const row of atExit ?? []) {
    merged.set(row.trade.id, row);
  }

  const candidates: Candidate[] = [];
  for (const row of merged.values()) {
    const entryOnBar = row.entryChartTime === chartTime;
    const exitOnBar = row.exitChartTime === chartTime;
    if (entryOnBar || exitOnBar) {
      candidates.push({ trade: row.trade, entryOnBar, exitOnBar });
    }
  }
  return resolveChartBarTradeMatch(candidates);
}

export function matchTradeForChartBar(
  trades: Trade[] | undefined,
  chartTime: number,
): ChartBarTradeMatch | null {
  if (!trades?.length) return null;

  const candidates: Candidate[] = [];
  for (const t of trades) {
    const entryOnBar = toChartTime(t.entry_time) === chartTime;
    const exitOnBar = toChartTime(t.exit_time) === chartTime;
    if (entryOnBar || exitOnBar) {
      candidates.push({ trade: t, entryOnBar, exitOnBar });
    }
  }
  return resolveChartBarTradeMatch(candidates);
}
