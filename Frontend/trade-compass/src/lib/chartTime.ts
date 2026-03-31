/**
 * Time base for lightweight-charts bar `time` vs API Unix seconds.
 *
 * Market candles from `/market-data` use `time` = bar open as Unix seconds (UTC epoch).
 * Backtest `Trade.entry_time` / `exit_time` use the same Unix seconds as those bars.
 *
 * The chart shifts each bar so the time scale matches **US Eastern** session-style display
 * (America/New_York, including EST/EDT), not a single fixed UTC offset.
 *
 * Contract:
 *   chartBarTimeSeconds = apiUnixSeconds + chartBarOffsetSeconds(apiUnixSeconds)
 */

/** Display / alignment zone for bar times (matches prior fixed-offset intent, now DST-aware). */
export const CHART_DISPLAY_TIME_ZONE = "America/New_York";

const CHART_BAR_OFFSET_FORMAT = new Intl.DateTimeFormat("en-CA", {
  timeZone: CHART_DISPLAY_TIME_ZONE,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hour12: false,
});

/** Max cached offset entries; evicts LRU when exceeded (bar times are keyed by UTC second). */
const OFFSET_CACHE_MAX = 50_000;

const offsetCache = new Map<number, number>();

function offsetCacheGet(secKey: number): number | undefined {
  const hit = offsetCache.get(secKey);
  if (hit === undefined) return undefined;
  offsetCache.delete(secKey);
  offsetCache.set(secKey, hit);
  return hit;
}

function offsetCacheSet(secKey: number, value: number): void {
  if (offsetCache.has(secKey)) {
    offsetCache.delete(secKey);
  } else if (offsetCache.size >= OFFSET_CACHE_MAX) {
    const first = offsetCache.keys().next().value as number | undefined;
    if (first !== undefined) offsetCache.delete(first);
  }
  offsetCache.set(secKey, value);
}

function chartBarOffsetSecondsInner(apiUnixSeconds: number): number {
  const instant = new Date(apiUnixSeconds * 1000);
  const parts = CHART_BAR_OFFSET_FORMAT.formatToParts(instant);

  const num = (type: Intl.DateTimeFormatPartTypes): number =>
    Number(parts.find((p) => p.type === type)?.value ?? 0);

  const y = num("year");
  const m = num("month") - 1;
  const d = num("day");
  const h = num("hour");
  const min = num("minute");
  const s = num("second");
  const asUtcMs = Date.UTC(y, m, d, h, min, s);
  return (asUtcMs - instant.getTime()) / 1000;
}

/**
 * Same offset math as {@link chartBarOffsetSeconds} but bypasses the UTC-second cache.
 * Used in tests to assert the cached path matches the direct computation.
 */
export function chartBarOffsetSecondsUncached(apiUnixSeconds: number): number {
  return chartBarOffsetSecondsInner(apiUnixSeconds);
}

function isSecondAlignedUnixSeconds(apiUnixSeconds: number): boolean {
  return Number.isInteger(apiUnixSeconds);
}

/**
 * Seconds to add to API Unix time so lightweight-charts' UTC-based axis reads like NY local
 * wall time for that instant (same approach as the historical fixed -5h, but EDT uses -4h).
 */
export function chartBarOffsetSeconds(apiUnixSeconds: number): number {
  if (!isSecondAlignedUnixSeconds(apiUnixSeconds)) {
    return chartBarOffsetSecondsInner(apiUnixSeconds);
  }
  const secKey = apiUnixSeconds;
  const cached = offsetCacheGet(secKey);
  if (cached !== undefined) {
    return cached;
  }
  const computed = chartBarOffsetSecondsInner(apiUnixSeconds);
  offsetCacheSet(secKey, computed);
  return computed;
}

export function toChartTime(apiUnixSeconds: number): number {
  return apiUnixSeconds + chartBarOffsetSeconds(apiUnixSeconds);
}

/**
 * Inverse of {@link toChartTime}. Uses fixed-point iteration because the offset depends on the
 * instant (DST). Converges in a few steps for all real bar times.
 */
export function fromChartTime(chartBarTimeSeconds: number): number {
  let api = chartBarTimeSeconds - chartBarOffsetSeconds(chartBarTimeSeconds);
  for (let i = 0; i < 8; i++) {
    const next = chartBarTimeSeconds - chartBarOffsetSeconds(api);
    if (Math.abs(next - api) < 0.5) {
      return Math.round(next);
    }
    api = next;
  }
  return Math.round(api);
}
