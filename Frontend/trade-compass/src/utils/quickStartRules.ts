/**
 * Quick Start (Strategy Lab): historical-params → indicator + default entry rules, and when
 * "Exit on indicator signal" is on, default close long / close short rules on the same indicator.
 */
import type { HistoricalParamsRow } from "@/hooks/useHistoricalParams";
import {
  INDICATOR_SIGNALS,
  type MultiIndicatorType,
  type SignalCondition,
  type TradeRule,
} from "@/types/trading";

/**
 * The standalone optimizer uses **regime** signals (e.g. "fast MA above slow" on
 * every bar), not one-off crossover events.  Quick Start must match that logic so
 * the Strategy Lab replay produces comparable results.
 */
const QS_REGIME_LONG: Partial<Record<MultiIndicatorType, SignalCondition>> = {
  ma: "ma_fast_above_slow",
  macd: "macd_above_signal",
};
const QS_REGIME_SHORT: Partial<Record<MultiIndicatorType, SignalCondition>> = {
  ma: "ma_fast_below_slow",
  macd: "macd_below_signal",
};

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

/**
 * Quick Start entry rules: prefer regime signals that match the optimizer's
 * continuous-position model.  Falls back to the first crossover signal for
 * indicator types without an explicit mapping.
 */
export function quickStartEntryRulesForIndicator(
  indicatorId: string,
  type: MultiIndicatorType,
): { longRule: TradeRule; shortRule: TradeRule } {
  const longCond = QS_REGIME_LONG[type];
  const shortCond = QS_REGIME_SHORT[type];
  if (longCond && shortCond) {
    const ts = Date.now();
    return {
      longRule: {
        conditions: [{ id: `qs-long-${ts}`, indicatorId, condition: longCond }],
        logic: "AND",
      },
      shortRule: {
        conditions: [{ id: `qs-short-${ts}`, indicatorId, condition: shortCond }],
        logic: "AND",
      },
    };
  }
  return defaultEntryRulesForIndicator(indicatorId, type);
}

/**
 * Quick Start exit rules: opposite regime signal so the simulator flips
 * position on regime change, matching the optimizer's always-in-market model.
 */
export function quickStartExitRulesForIndicator(
  indicatorId: string,
  type: MultiIndicatorType,
): { longExitRule: TradeRule; shortExitRule: TradeRule } {
  const closeLongCond = QS_REGIME_SHORT[type]; // close long when regime flips short
  const closeShortCond = QS_REGIME_LONG[type]; // close short when regime flips long
  if (closeLongCond && closeShortCond) {
    const ts = Date.now();
    return {
      longExitRule: {
        conditions: [{ id: `qs-exit-long-${ts}`, indicatorId, condition: closeLongCond }],
        logic: "AND",
      },
      shortExitRule: {
        conditions: [{ id: `qs-exit-short-${ts}`, indicatorId, condition: closeShortCond }],
        logic: "AND",
      },
    };
  }
  return defaultExitRulesForIndicator(indicatorId, type);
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
