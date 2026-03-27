/**
 * Keeps Strategy Lab `IndicatorConfig[]` aligned with chart overlay toggles
 * (`IndicatorType[]`), so mobile pills and Control bar stay consistent with
 * the strategyIndicators effect in Index.tsx.
 */

import type {
  IndicatorConfig,
  IndicatorType,
  MultiIndicatorType,
  RsiChartParams,
  MacdChartParams,
  BollingerChartParams,
  EmaChartParams,
  SmaChartParams,
  DonchianChartParams,
  WilliamsChartParams,
} from "@/types/trading";
import { INDICATOR_INFO } from "@/types/trading";

export interface ChartParamBundle {
  rsiParams: RsiChartParams;
  macdParams: MacdChartParams;
  bollingerParams: BollingerChartParams;
  emaParams: EmaChartParams;
  smaParams: SmaChartParams;
  atrParams: { period: number };
  donchianParams: DonchianChartParams;
  williamsParams: WilliamsChartParams;
}

export function indicatorTypeToLabType(indicator: IndicatorType): MultiIndicatorType | null {
  const map: Record<IndicatorType, MultiIndicatorType> = {
    sma: "ma",
    ema: "ema",
    rsi: "rsi",
    macd: "macd",
    bollinger: "boll",
    atr: "atr",
    donchian: "donchian",
    williams: "williams",
    obv: "obv",
  };
  return map[indicator] ?? null;
}

export function labTypeToIndicatorType(lab: MultiIndicatorType): IndicatorType | null {
  const map: Record<MultiIndicatorType, IndicatorType | null> = {
    ma: "sma",
    ema: "ema",
    rsi: "rsi",
    macd: "macd",
    boll: "bollinger",
    atr: "atr",
    donchian: "donchian",
    williams: "williams",
    obv: "obv",
    sr: null,
  };
  return map[lab];
}

function buildNewLabConfig(labType: MultiIndicatorType, params: ChartParamBundle): IndicatorConfig {
  const id = `${labType}-${Date.now()}`;
  const label = INDICATOR_INFO[labType].label;

  switch (labType) {
    case "ma":
      return {
        id,
        type: "ma",
        label,
        params: {
          fast_period: params.smaParams.fast,
          slow_period: params.smaParams.slow,
        },
      };
    case "ema":
      return {
        id,
        type: "ema",
        label,
        params: {
          fast_period: params.emaParams.fast,
          slow_period: params.emaParams.slow,
        },
      };
    case "rsi":
      return {
        id,
        type: "rsi",
        label,
        params: {
          rsi_period: params.rsiParams.period,
          overbought: params.rsiParams.overbought,
          oversold: params.rsiParams.oversold,
        },
      };
    case "macd":
      return {
        id,
        type: "macd",
        label,
        params: {
          fast_ema: params.macdParams.fast,
          slow_ema: params.macdParams.slow,
          signal_period: params.macdParams.signal,
        },
      };
    case "boll":
      return {
        id,
        type: "boll",
        label,
        params: {
          bb_period: params.bollingerParams.period,
          bb_std: params.bollingerParams.std,
        },
      };
    case "atr":
      return {
        id,
        type: "atr",
        label,
        params: { atr_period: params.atrParams.period },
      };
    case "donchian":
      return {
        id,
        type: "donchian",
        label,
        params: { dc_period: params.donchianParams.period },
      };
    case "williams":
      return {
        id,
        type: "williams",
        label,
        params: {
          wr_period: params.williamsParams.period,
          oversold: params.williamsParams.oversold,
          overbought: params.williamsParams.overbought,
        },
      };
    case "obv":
      return {
        id,
        type: "obv",
        label,
        params: {},
      };
    default:
      return {
        id,
        type: labType,
        label,
        params: {},
      };
  }
}

/**
 * Merge Strategy Lab list with the chart's active overlay list.
 * Preserves `sr` entries; adds/removes chart-linked types to match `chartIndicators`.
 */
export function syncStrategyIndicatorsWithChart(
  prev: IndicatorConfig[],
  chartIndicators: IndicatorType[],
  chartParams: ChartParamBundle,
): IndicatorConfig[] {
  const chartSet = new Set(chartIndicators);

  let result = prev.filter((ind) => {
    if (ind.type === "sr") return true;
    const chartKey = labTypeToIndicatorType(ind.type);
    if (chartKey === null) return true;
    return chartSet.has(chartKey);
  });

  const labTypesPresent = new Set(result.map((i) => i.type));

  for (const chartInd of chartIndicators) {
    const labType = indicatorTypeToLabType(chartInd);
    if (!labType || labTypesPresent.has(labType)) continue;
    result = [...result, buildNewLabConfig(labType, chartParams)];
    labTypesPresent.add(labType);
  }

  return result;
}
