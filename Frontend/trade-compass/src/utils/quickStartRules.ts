/**
 * Quick Start (Strategy Lab): historical-params → indicator + default entry rules, and when
 * "Exit on indicator signal" is on, default close long / close short rules on the same indicator.
 */
import type { HistoricalParamsRow } from "@/hooks/useHistoricalParams";
import { INDICATOR_SIGNALS, type MultiIndicatorType, type TradeRule } from "@/types/trading";

export function mapBackendStrategyToIndicatorType(bestStrategy: string): MultiIndicatorType | null {
  const u = bestStrategy.trim().toUpperCase();
  if (u === "MA") return "ma";
  if (u === "MACD") return "macd";
  return null;
}

export function pickBestHistoricalRow(rows: HistoricalParamsRow[]): HistoricalParamsRow | null {
  const supported = rows.filter((r) => mapBackendStrategyToIndicatorType(r.best_strategy) !== null);
  if (supported.length === 0) return null;
  return supported.reduce((best, row) => (row.sharpe_ratio > best.sharpe_ratio ? row : best));
}

export function defaultEntryRulesForIndicator(
  indicatorId: string,
  type: MultiIndicatorType,
): { longRule: TradeRule; shortRule: TradeRule } {
  const signals = INDICATOR_SIGNALS[type] ?? [];
  const longSig = signals.find((s) => s.direction === "long");
  const shortSig = signals.find((s) => s.direction === "short");
  const empty = (): TradeRule => ({ conditions: [], logic: "AND" as const });
  if (!longSig || !shortSig) {
    return { longRule: empty(), shortRule: empty() };
  }
  const ts = Date.now();
  return {
    longRule: {
      conditions: [{ id: `qs-long-${ts}`, indicatorId, condition: longSig.value }],
      logic: "AND",
    },
    shortRule: {
      conditions: [{ id: `qs-short-${ts}`, indicatorId, condition: shortSig.value }],
      logic: "AND",
    },
  };
}

/** Close long: first short-direction signal; close short: first long-direction signal (INDICATOR_SIGNALS order, same convention as defaultEntryRulesForIndicator). */
export function defaultExitRulesForIndicator(
  indicatorId: string,
  type: MultiIndicatorType,
): { longExitRule: TradeRule; shortExitRule: TradeRule } {
  const signals = INDICATOR_SIGNALS[type] ?? [];
  const firstLong = signals.find((s) => s.direction === "long");
  const firstShort = signals.find((s) => s.direction === "short");
  const empty = (): TradeRule => ({ conditions: [], logic: "AND" as const });
  if (!firstLong || !firstShort) {
    return { longExitRule: empty(), shortExitRule: empty() };
  }
  const ts = Date.now();
  return {
    longExitRule: {
      conditions: [{ id: `qs-exit-long-${ts}`, indicatorId, condition: firstShort.value }],
      logic: "AND",
    },
    shortExitRule: {
      conditions: [{ id: `qs-exit-short-${ts}`, indicatorId, condition: firstLong.value }],
      logic: "AND",
    },
  };
}
