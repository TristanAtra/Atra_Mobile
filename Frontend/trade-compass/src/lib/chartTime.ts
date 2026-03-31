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

/**
 * Seconds to add to API Unix time so lightweight-charts' UTC-based axis reads like NY local
 * wall time for that instant (same approach as the historical fixed -5h, but EDT uses -4h).
 */
export function chartBarOffsetSeconds(apiUnixSeconds: number): number {
  const instant = new Date(apiUnixSeconds * 1000);
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: CHART_DISPLAY_TIME_ZONE,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  }).formatToParts(instant);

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
