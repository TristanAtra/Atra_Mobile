import type {
  BollingerChartParams,
  DonchianChartParams,
  EmaChartParams,
  MacdChartParams,
  ObvChartParams,
  RsiChartParams,
  SmaChartParams,
  WilliamsChartParams,
} from "@/types/trading";

export interface IndicatorDataPoint {
  time: number;
  value?: number;
  // Optional secondary value (e.g., slow EMA/SMA for crossover)
  alt?: number;
  // For MACD
  macd?: number;
  signal?: number;
  histogram?: number;
  // For Bollinger / Donchian
  upper?: number;
  middle?: number;
  lower?: number;
}

export interface IndicatorCustomParams {
  sma?: SmaChartParams;
  rsi?: RsiChartParams;
  macd?: MacdChartParams;
  bollinger?: BollingerChartParams;
  ema?: EmaChartParams;
  atr?: { period: number };
  donchian?: DonchianChartParams;
  williams?: WilliamsChartParams;
  obv?: ObvChartParams;
}
