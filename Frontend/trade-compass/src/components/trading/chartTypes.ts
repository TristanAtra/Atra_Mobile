// Shared TypeScript types for the TradingChart component tree.
// Centralizes the large ref-parameter interfaces to avoid bloating individual files.

import type { MutableRefObject, Dispatch, SetStateAction } from "react";
import type { IChartApi, ISeriesApi } from "lightweight-charts";
import type {
  Candle,
  ChartType,
  Trade,
  SwingLevel,
  IndicatorType,
  RsiChartParams,
  MacdChartParams,
  BollingerChartParams,
  EmaChartParams,
  DonchianChartParams,
  WilliamsChartParams,
  ObvChartParams,
} from "@/types/trading";
import type { IndicatorDataPoint } from "@/types/indicators";
import type { ChartBarTradeIndex } from "@/lib/chartTradeMatch";
import type { HoveredCandleInfo } from "./chartDataUtils";

/** Props for the public TradingChart component. */
export interface TradingChartProps {
  data: Candle[];
  trades?: Trade[];
  swingLevels?: SwingLevel[];
  isLoading?: boolean;
  chartType?: ChartType;
  activeIndicators?: IndicatorType[];
  indicatorData?: Partial<Record<IndicatorType, IndicatorDataPoint[] | undefined>>;
  supportOffset?: number;
  resistanceOffset?: number;
  symbol?: string;
  assetClass?: "forex" | "stock" | "crypto";
  rsiParams?: RsiChartParams;
  macdParams?: MacdChartParams;
  bollingerParams?: BollingerChartParams;
  emaParams?: EmaChartParams;
  donchianParams?: DonchianChartParams;
  williamsParams?: WilliamsChartParams;
  obvParams?: ObvChartParams;
  atrParams?: { period: number };
  onLoadMoreData?: (beforeTimestamp: number) => void;
  isLoadingMore?: boolean;
  hasReachedEnd?: boolean;
  initialVisibleRange?: { from: number; to: number } | null;
  onVisibleRangeChange?: (range: { from: number; to: number }) => void;
  /** When true, uses shorter min heights for mobile/tablet viewports */
  compact?: boolean;
  /** Additional CSS classes for the root container */
  className?: string;
}

/** Parameters for useChartCreation hook. */
export interface UseChartCreationParams {
  mounted: boolean;
  compact: boolean;
  chartType: ChartType;
  priceDecimals: number;

  data: Candle[];
  indicatorData: Partial<Record<string, IndicatorDataPoint[] | undefined>>;
  initialVisibleRange?: { from: number; to: number } | null;
  rsiParams: RsiChartParams;
  williamsParams: WilliamsChartParams;

  showAtr: boolean;
  showRsi: boolean;
  showMacd: boolean;
  showWilliams: boolean;
  showObv: boolean;

  setHoveredCandle: Dispatch<SetStateAction<HoveredCandleInfo | null>>;

  containerRef: MutableRefObject<HTMLDivElement | null>;
  chartRef: MutableRefObject<IChartApi | null>;
  seriesRef: MutableRefObject<
    ISeriesApi<"Candlestick"> | ISeriesApi<"Bar"> | ISeriesApi<"Line"> | null
  >;
  levelSeriesRef: MutableRefObject<ISeriesApi<"Line">[]>;
  overlaySeriesRef: MutableRefObject<ISeriesApi<"Line">[]>;
  indicatorRefSeriesRef: MutableRefObject<Map<string, ISeriesApi<"Line">>>;
  lastHoveredPanelRef: MutableRefObject<HoveredCandleInfo | null>;
  tradeIndexRef: MutableRefObject<ChartBarTradeIndex>;
  lastVisibleRangeRef: MutableRefObject<{ from: number; to: number } | null>;
  isInitializingRef: MutableRefObject<boolean>;
  isSyncingTimeScaleRef: MutableRefObject<boolean>;
  lazyLoadDebounceRef: MutableRefObject<ReturnType<typeof setTimeout> | null>;
  obvDataRef: MutableRefObject<IndicatorDataPoint[] | undefined>;

  atrChartRef: MutableRefObject<IChartApi | null>;
  rsiChartRef: MutableRefObject<IChartApi | null>;
  macdChartRef: MutableRefObject<IChartApi | null>;
  williamsChartRef: MutableRefObject<IChartApi | null>;
  obvChartRef: MutableRefObject<IChartApi | null>;

  atrSeriesRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  rsiSeriesRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  rsiOverboughtRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  rsiOversoldRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  williamsSeriesRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  williamsOverboughtRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  williamsOversoldRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  obvSeriesRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  macdHistogramRef: MutableRefObject<ISeriesApi<"Histogram"> | null>;
  macdLineRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  macdSignalRef: MutableRefObject<ISeriesApi<"Line"> | null>;

  bollingerUpperRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  bollingerMiddleRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  bollingerLowerRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  donchianUpperRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  donchianMiddleRef: MutableRefObject<ISeriesApi<"Line"> | null>;
  donchianLowerRef: MutableRefObject<ISeriesApi<"Line"> | null>;
}
