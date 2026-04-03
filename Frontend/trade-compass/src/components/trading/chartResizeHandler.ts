// Resize handler factory for the TradingChart component tree.
// Creates a ResizeObserver + window resize listener that keeps
// all chart instances sized correctly.
// Extracted from useChartCreation.ts.

import type { IChartApi } from "lightweight-charts";

export interface ChartResizeRefs {
  containerRef: { current: HTMLElement | null };
  chartRef: { current: IChartApi | null };
  atrChartRef: { current: IChartApi | null };
  rsiChartRef: { current: IChartApi | null };
  macdChartRef: { current: IChartApi | null };
  williamsChartRef: { current: IChartApi | null };
  obvChartRef: { current: IChartApi | null };
}

export interface ChartResizeCleanup {
  destroy: () => void;
}

/**
 * Set up a ResizeObserver + window resize listener that keeps all chart
 * instances properly sized.  Returns a cleanup object.
 */
export function attachResizeHandler(
  container: HTMLElement,
  refs: ChartResizeRefs,
  minMainHeight: number,
  compact: boolean,
  showAtr: boolean,
  showRsi: boolean,
  showMacd: boolean,
  showWilliams: boolean,
  showObv: boolean,
): ChartResizeCleanup {
  const handleResize = () => {
    if (!refs.containerRef.current) return;
    const width = refs.containerRef.current.clientWidth;
    const mainEl = refs.containerRef.current.querySelector("#main-chart") as HTMLElement | null;
    const atrEl = refs.containerRef.current.querySelector("#atr-chart") as HTMLElement | null;
    const rsiEl = refs.containerRef.current.querySelector("#rsi-chart") as HTMLElement | null;
    const macdEl = refs.containerRef.current.querySelector("#macd-chart") as HTMLElement | null;
    const williamsEl = refs.containerRef.current.querySelector(
      "#williams-chart",
    ) as HTMLElement | null;
    const obvEl = refs.containerRef.current.querySelector("#obv-chart") as HTMLElement | null;

    let rh = mainEl?.clientHeight || 0;
    if (rh < 100) {
      const ch = refs.containerRef.current.clientHeight || window.innerHeight * 0.6;
      const rsH = compact ? 80 : 120;
      const rmH = compact ? 100 : 150;
      const ih =
        (showAtr ? rsH : 0) +
        (showRsi ? rsH : 0) +
        (showMacd ? rmH : 0) +
        (showWilliams ? rsH : 0) +
        (showObv ? rsH : 0);
      rh = Math.max(minMainHeight, ch - ih);
    }
    rh = Math.max(minMainHeight, rh);

    refs.chartRef.current?.applyOptions({ width, height: rh });
    const ah = atrEl?.clientHeight || 0;
    if (refs.atrChartRef.current && ah > 0)
      refs.atrChartRef.current.applyOptions({ width, height: ah });
    const rH = rsiEl?.clientHeight || 0;
    if (refs.rsiChartRef.current && rH > 0)
      refs.rsiChartRef.current.applyOptions({ width, height: rH });
    const mh = macdEl?.clientHeight || 0;
    if (refs.macdChartRef.current && mh > 0)
      refs.macdChartRef.current.applyOptions({ width, height: mh });
    const wh = williamsEl?.clientHeight || 0;
    if (refs.williamsChartRef.current && wh > 0)
      refs.williamsChartRef.current.applyOptions({ width, height: wh });
    const oh = obvEl?.clientHeight || 0;
    if (refs.obvChartRef.current && oh > 0)
      refs.obvChartRef.current.applyOptions({ width, height: oh });
  };

  const ro = new ResizeObserver(() => {
    requestAnimationFrame(handleResize);
  });
  ro.observe(container);
  const parentEl = container.parentElement;
  if (parentEl) ro.observe(parentEl);
  window.addEventListener("resize", handleResize);
  handleResize();
  const rafId = requestAnimationFrame(handleResize);

  return {
    destroy() {
      cancelAnimationFrame(rafId);
      ro.disconnect();
      window.removeEventListener("resize", handleResize);
    },
  };
}
