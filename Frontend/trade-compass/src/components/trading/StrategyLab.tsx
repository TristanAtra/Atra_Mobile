import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type Dispatch,
  type SetStateAction,
} from "react";
import { toast } from "sonner";
import { Play, Loader2, Beaker, X, Zap, Info } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import {
  type BacktestResult,
  type AssetClass,
  type ChartIndicatorSync,
  type IndicatorConfig,
  type TradeRule,
  type MultiIndicatorBacktestParams,
  INDICATOR_INFO,
  DEFAULT_INDICATOR_PARAMS,
} from "@/types/trading";
import { cn } from "@/lib/utils";
import { logger } from "@/lib/logger";
import { useHistoricalParams } from "@/hooks/useHistoricalParams";
import {
  mapBackendStrategyToIndicatorType,
  pickBestHistoricalRow,
  quickStartEntryRulesForIndicator,
  quickStartExitRulesForIndicator,
} from "@/utils/quickStartRules";
import { IndicatorSelector } from "./IndicatorSelector";
import { RuleBuilder, ExitRuleBuilder } from "./RuleBuilder";
import { BacktestResults } from "./BacktestResults";

interface StrategyLabProps {
  symbol: string;
  timeframe: string;
  sensitivity: number;
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  onRunBacktest: (params: MultiIndicatorBacktestParams) => void;
  onSyncAllIndicators?: (sync: ChartIndicatorSync) => void;
  result?: BacktestResult | null;
  isLoading?: boolean;
  // Unified indicators state (lifted from parent)
  indicators: IndicatorConfig[];
  onIndicatorsChange: (indicators: IndicatorConfig[]) => void;
  // Strategy settings (lifted to parent for persistence)
  longRule: TradeRule;
  onLongRuleChange: Dispatch<SetStateAction<TradeRule>>;
  shortRule: TradeRule;
  onShortRuleChange: Dispatch<SetStateAction<TradeRule>>;
  /** When "Exit on indicator signal" is on: per-side exit conditions (Strategy Lab step 2). */
  longExitRule: TradeRule;
  onLongExitRuleChange: Dispatch<SetStateAction<TradeRule>>;
  shortExitRule: TradeRule;
  onShortExitRuleChange: Dispatch<SetStateAction<TradeRule>>;
  tradeLong: boolean;
  onTradeLongChange: Dispatch<SetStateAction<boolean>>;
  tradeShort: boolean;
  onTradeShortChange: Dispatch<SetStateAction<boolean>>;
  initialCapital: number;
  onInitialCapitalChange: Dispatch<SetStateAction<number>>;
  lookbackBarsInput: string;
  onLookbackBarsInputChange: Dispatch<SetStateAction<string>>;
  tp: number | null;
  onTpChange: Dispatch<SetStateAction<number | null>>;
  sl: number | null;
  onSlChange: Dispatch<SetStateAction<number | null>>;
  oppositeSignal: boolean;
  onOppositeSignalChange: Dispatch<SetStateAction<boolean>>;
  maxHoldingCandles: number | undefined;
  onMaxHoldingCandlesChange: Dispatch<SetStateAction<number | undefined>>;
  currentStep: 1 | 2;
  onCurrentStepChange: Dispatch<SetStateAction<1 | 2>>;
}

const isFiniteNumber = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

const formatSignedPct = (v: unknown, digits = 2) =>
  isFiniteNumber(v) ? `${v >= 0 ? "+" : ""}${v.toFixed(digits)}%` : "—";

const FOREX_CURRENCY_CODES = new Set<string>([
  "AED",
  "AFN",
  "ALL",
  "AMD",
  "ANG",
  "AOA",
  "ARS",
  "AUD",
  "AWG",
  "AZN",
  "BAM",
  "BBD",
  "BDT",
  "BGN",
  "BHD",
  "BIF",
  "BMD",
  "BND",
  "BOB",
  "BRL",
  "BSD",
  "BTN",
  "BWP",
  "BYN",
  "BZD",
  "CAD",
  "CDF",
  "CHF",
  "CLP",
  "CNY",
  "COP",
  "CRC",
  "CUP",
  "CVE",
  "CZK",
  "DJF",
  "DKK",
  "DOP",
  "DZD",
  "EGP",
  "ERN",
  "ETB",
  "EUR",
  "FJD",
  "FKP",
  "GBP",
  "GEL",
  "GGP",
  "GHS",
  "GIP",
  "GMD",
  "GNF",
  "GTQ",
  "GYD",
  "HKD",
  "HNL",
  "HRK",
  "HTG",
  "HUF",
  "IDR",
  "ILS",
  "IMP",
  "INR",
  "IQD",
  "IRR",
  "ISK",
  "JEP",
  "JMD",
  "JOD",
  "JPY",
  "KES",
  "KGS",
  "KHR",
  "KMF",
  "KPW",
  "KRW",
  "KWD",
  "KYD",
  "KZT",
  "LAK",
  "LBP",
  "LKR",
  "LRD",
  "LSL",
  "LYD",
  "MAD",
  "MDL",
  "MGA",
  "MKD",
  "MMK",
  "MNT",
  "MOP",
  "MRU",
  "MUR",
  "MVR",
  "MWK",
  "MXN",
  "MYR",
  "MZN",
  "NAD",
  "NGN",
  "NIO",
  "NOK",
  "NPR",
  "NZD",
  "OMR",
  "PAB",
  "PEN",
  "PGK",
  "PHP",
  "PKR",
  "PLN",
  "PYG",
  "QAR",
  "RON",
  "RSD",
  "RUB",
  "RWF",
  "SAR",
  "SBD",
  "SCR",
  "SDG",
  "SEK",
  "SGD",
  "SHP",
  "SLL",
  "SOS",
  "SRD",
  "SSP",
  "STN",
  "SVC",
  "SYP",
  "SZL",
  "THB",
  "TJS",
  "TMT",
  "TND",
  "TOP",
  "TRY",
  "TTD",
  "TWD",
  "TZS",
  "UAH",
  "UGX",
  "USD",
  "UYU",
  "UZS",
  "VES",
  "VND",
  "VUV",
  "WST",
  "XAF",
  "XCD",
  "XOF",
  "XPF",
  "XAU",
  "XAG",
  "XPT",
  "XPD",
  "YER",
  "ZAR",
  "ZMW",
  "ZWL",
]);

const CRYPTO_BASE_CODES = new Set<string>([
  "BTC",
  "ETH",
  "USDT",
  "USDC",
  "BNB",
  "XRP",
  "ADA",
  "DOGE",
  "SOL",
  "TRX",
  "DOT",
  "MATIC",
  "LTC",
  "BCH",
  "XLM",
  "UNI",
  "AVAX",
  "LINK",
  "ETC",
  "ATOM",
  "ICP",
  "ALGO",
  "NEAR",
  "APT",
  "FIL",
  "HBAR",
]);

const CRYPTO_QUOTE_CODES = ["USDT", "USDC", "USD", "BTC", "ETH", "EUR"] as const;

const detectAssetClass = (symbol: string): AssetClass => {
  if (!symbol) return "stock";

  const normalized = symbol.trim().toUpperCase();
  if (normalized.startsWith("C:")) return "forex";
  if (normalized.startsWith("X:")) return "crypto";

  const clean = normalized.replace(/[^A-Z0-9.]/g, "");
  const alpha = clean.replace(/[^A-Z]/g, "");

  if (alpha.length === 6) {
    const base = alpha.slice(0, 3);
    const quote = alpha.slice(3, 6);
    if (FOREX_CURRENCY_CODES.has(base) && FOREX_CURRENCY_CODES.has(quote)) {
      return "forex";
    }
  }

  for (const quote of CRYPTO_QUOTE_CODES) {
    if (alpha.endsWith(quote) && alpha.length > quote.length) {
      const base = alpha.slice(0, -quote.length);
      if (CRYPTO_BASE_CODES.has(base)) {
        return "crypto";
      }
    }
  }

  if (/^[A-Z0-9.]{1,7}$/.test(clean)) {
    return "stock";
  }

  return "stock";
};

// Empty rule template
const createEmptyRule = (): TradeRule => ({
  conditions: [],
  logic: "AND",
});

function formatQuickStartDateRange(dataStart: string, dataEnd: string): string {
  const fmt = new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  });
  const a = new Date(dataStart);
  const b = new Date(dataEnd);
  if (Number.isNaN(a.getTime()) || Number.isNaN(b.getTime())) {
    return `${dataStart} → ${dataEnd}`;
  }
  return `${fmt.format(a)} → ${fmt.format(b)}`;
}

export function StrategyLab({
  symbol,
  timeframe,
  sensitivity,
  isOpen,
  onOpenChange,
  onRunBacktest,
  onSyncAllIndicators,
  result,
  isLoading,
  indicators,
  onIndicatorsChange,
  longRule,
  onLongRuleChange: setLongRule,
  shortRule,
  onShortRuleChange: setShortRule,
  longExitRule,
  onLongExitRuleChange: setLongExitRule,
  shortExitRule,
  onShortExitRuleChange: setShortExitRule,
  tradeLong,
  onTradeLongChange: setTradeLong,
  tradeShort,
  onTradeShortChange: setTradeShort,
  initialCapital,
  onInitialCapitalChange: setInitialCapital,
  lookbackBarsInput,
  onLookbackBarsInputChange: setLookbackBarsInput,
  tp,
  onTpChange: setTp,
  sl,
  onSlChange: setSl,
  oppositeSignal,
  onOppositeSignalChange: setOppositeSignal,
  maxHoldingCandles,
  onMaxHoldingCandlesChange: setMaxHoldingCandles,
  currentStep,
  onCurrentStepChange: setCurrentStep,
}: StrategyLabProps) {
  const assetClass = useMemo(() => detectAssetClass(symbol), [symbol]);
  const assetLabel = assetClass === "forex" ? "Forex" : assetClass === "stock" ? "Stock" : "Crypto";

  const { refetch: refetchHistoricalParams } = useHistoricalParams(symbol, timeframe);

  const [quickStartBanner, setQuickStartBanner] = useState<{
    barsTested: number;
    dateRangeLabel: string;
    /** Set when Quick Start applied default indicator exit rules (opposite-signal exit was on). */
    exitsAutoFilled?: boolean;
    /** Metrics stored by the standalone optimizer — shown as a reference next to the replay results. */
    optimizerMetrics?: { totalReturn: number; sharpeRatio: number; maxDrawdown: number };
  } | null>(null);
  const [quickStartNoData, setQuickStartNoData] = useState(false);
  const [quickStartFetching, setQuickStartFetching] = useState(false);
  const [quickStartPendingRun, setQuickStartPendingRun] = useState(false);
  const quickStartRunRef = useRef(false);

  useEffect(() => {
    setQuickStartNoData(false);
  }, [symbol, timeframe]);

  const isStepComplete = useCallback(
    (step: 1 | 2): boolean => {
      switch (step) {
        case 1: {
          const n = parseInt(lookbackBarsInput, 10);
          const lookbackOk = Number.isFinite(n) && n >= 100 && n <= 50000 && initialCapital > 0;
          const directionOk = tradeLong || tradeShort;
          const indicatorsOk = indicators.length >= 1;
          return lookbackOk && directionOk && indicatorsOk;
        }
        case 2: {
          const longOk = !tradeLong || longRule.conditions.length >= 1;
          const shortOk = !tradeShort || shortRule.conditions.length >= 1;
          return longOk && shortOk;
        }
        default:
          return false;
      }
    },
    [
      lookbackBarsInput,
      initialCapital,
      tradeLong,
      tradeShort,
      indicators.length,
      longRule.conditions.length,
      shortRule.conditions.length,
    ],
  );

  const canRunBacktest =
    isStepComplete(1) &&
    isStepComplete(2) &&
    indicators.length >= 1 &&
    (tradeLong ? longRule.conditions.length >= 1 : true) &&
    (tradeShort ? shortRule.conditions.length >= 1 : true);

  // Indicator management - using parent state via props
  const handleAddIndicator = useCallback(
    (indicator: IndicatorConfig) => {
      onIndicatorsChange([...indicators, indicator]);
    },
    [indicators, onIndicatorsChange],
  );

  const handleRemoveIndicator = useCallback(
    (id: string) => {
      onIndicatorsChange(indicators.filter((ind) => ind.id !== id));
      // Also remove conditions that reference this indicator
      setLongRule((prev) => ({
        ...prev,
        conditions: prev.conditions.filter((c) => c.indicatorId !== id),
      }));
      setShortRule((prev) => ({
        ...prev,
        conditions: prev.conditions.filter((c) => c.indicatorId !== id),
      }));
      setLongExitRule((prev) => ({
        ...prev,
        conditions: prev.conditions.filter((c) => c.indicatorId !== id),
      }));
      setShortExitRule((prev) => ({
        ...prev,
        conditions: prev.conditions.filter((c) => c.indicatorId !== id),
      }));
    },
    [indicators, onIndicatorsChange],
  );

  const handleUpdateIndicator = useCallback(
    (id: string, params: IndicatorConfig["params"]) => {
      onIndicatorsChange(indicators.map((ind) => (ind.id === id ? { ...ind, params } : ind)));
    },
    [indicators, onIndicatorsChange],
  );

  // Sync chart indicators before backtest - pass full configs
  const syncChartIndicators = useCallback(
    (indicatorList: IndicatorConfig[]) => {
      if (!onSyncAllIndicators) return;
      onSyncAllIndicators({
        indicators: indicatorList,
        clearExisting: true,
      });
    },
    [onSyncAllIndicators],
  );

  const executeBacktestFromState = useCallback(() => {
    if (indicators.length === 0) {
      toast.warning("No indicators added", {
        description: "Add at least one indicator to run a backtest",
      });
      return;
    }

    if (longRule.conditions.length === 0 && shortRule.conditions.length === 0) {
      toast.warning("No entry rules defined", {
        description: "Add at least one condition to Long Entry or Short Entry",
      });
      return;
    }

    if (oppositeSignal) {
      const longMissingExit = tradeLong && longExitRule.conditions.length === 0;
      const shortMissingExit = tradeShort && shortExitRule.conditions.length === 0;
      if (longMissingExit || shortMissingExit) {
        toast.warning("Add indicator exit conditions", {
          description:
            "Exit on indicator signal is on. Add at least one exit condition for each enabled direction (Close long / Close short).",
        });
        return;
      }
    }

    const hasAnyExit =
      tp !== null || sl !== null || oppositeSignal || maxHoldingCandles !== undefined;

    if (!hasAnyExit) {
      toast.warning("No exit rules defined", {
        description:
          "Trades may never close. Consider adding TP/SL, indicator exit, or a time limit.",
      });
    }

    const n = parseInt(lookbackBarsInput, 10);
    if (!Number.isFinite(n) || n < 100) {
      toast.warning("Lookback bars must be at least 100", {
        description: "Enter a number between 100 and 50000.",
        duration: 2000,
      });
      return;
    }

    toast.info("Starting backtest...", { duration: 1500 });

    syncChartIndicators(indicators);

    const lookbackBars = Math.min(50000, Math.max(100, n));

    const exit_rules: MultiIndicatorBacktestParams["exit_rules"] = {
      tp,
      sl,
      opposite_signal: oppositeSignal,
      max_holding_candles: maxHoldingCandles,
    };
    if (oppositeSignal) {
      if (longExitRule.conditions.length > 0) {
        exit_rules.signal_exit_long = longExitRule;
      }
      if (shortExitRule.conditions.length > 0) {
        exit_rules.signal_exit_short = shortExitRule;
      }
    }

    const params: MultiIndicatorBacktestParams = {
      symbol,
      timeframe,
      asset_class: assetClass,
      initial_capital: initialCapital,
      indicators,
      entry_rules: {
        long: longRule,
        short: shortRule,
      },
      exit_rules,
      lookback_bars: lookbackBars,
    };

    logger.log("=== MULTI-INDICATOR BACKTEST ===");
    logger.log("Params:", JSON.stringify(params, null, 2));

    onRunBacktest(params);
  }, [
    indicators,
    longRule,
    shortRule,
    longExitRule,
    shortExitRule,
    tradeLong,
    tradeShort,
    tp,
    sl,
    oppositeSignal,
    maxHoldingCandles,
    lookbackBarsInput,
    symbol,
    timeframe,
    assetClass,
    initialCapital,
    onRunBacktest,
    syncChartIndicators,
  ]);

  const handleRunBacktest = () => {
    setQuickStartBanner(null);
    setQuickStartNoData(false);
    executeBacktestFromState();
  };

  const handleQuickStart = useCallback(async () => {
    if (isLoading || quickStartFetching) return;
    setQuickStartFetching(true);
    setQuickStartNoData(false);
    try {
      const { data } = await refetchHistoricalParams();
      const row = data?.length ? pickBestHistoricalRow(data) : null;
      if (!row) {
        setQuickStartNoData(true);
        setQuickStartFetching(false);
        return;
      }

      const indicatorType = mapBackendStrategyToIndicatorType(row.best_strategy);
      if (!indicatorType) {
        toast.error("Unsupported strategy", {
          description: `Historical result strategy "${row.best_strategy}" is not supported for Quick Start.`,
        });
        setQuickStartFetching(false);
        return;
      }

      const id = `qs-${indicatorType}-${Date.now()}`;
      const baseParams = { ...DEFAULT_INDICATOR_PARAMS[indicatorType] };
      const p = row.parameters;
      if (indicatorType === "ma") {
        if (typeof p.fast_period === "number" && Number.isFinite(p.fast_period)) {
          baseParams.fast_period = p.fast_period;
        }
        if (typeof p.slow_period === "number" && Number.isFinite(p.slow_period)) {
          baseParams.slow_period = p.slow_period;
        }
      } else {
        if (typeof p.fast_period === "number" && Number.isFinite(p.fast_period)) {
          baseParams.fast_ema = p.fast_period;
        }
        if (typeof p.slow_period === "number" && Number.isFinite(p.slow_period)) {
          baseParams.slow_ema = p.slow_period;
        }
        if (typeof p.signal_period === "number" && Number.isFinite(p.signal_period)) {
          baseParams.signal_period = p.signal_period;
        }
      }

      const nextIndicator: IndicatorConfig = {
        id,
        type: indicatorType,
        label: INDICATOR_INFO[indicatorType].label,
        params: baseParams,
      };

      // Use regime signals (ma_fast_above_slow, macd_above_signal, …) to match
      // the optimizer's continuous-position model instead of one-off crossover events.
      const { longRule: nextLong, shortRule: nextShort } = quickStartEntryRulesForIndicator(
        id,
        indicatorType,
      );

      // Match optimizer lookback: use stored bars_tested (typically 2000)
      const barsTested = row.bars_tested;
      if (barsTested && barsTested >= 100) {
        setLookbackBarsInput(String(barsTested));
      }

      // Optimizer runs with no TP/SL and no max-holding limit
      setTp(null);
      setSl(null);
      setMaxHoldingCandles(undefined);

      // Force opposite-signal exit ON: the optimizer always flips between long/short
      setOppositeSignal(true);

      const { longExitRule: nextLongExit, shortExitRule: nextShortExit } =
        quickStartExitRulesForIndicator(id, indicatorType);

      setQuickStartBanner({
        barsTested: row.bars_tested,
        dateRangeLabel: formatQuickStartDateRange(row.data_start, row.data_end),
        exitsAutoFilled: true,
        optimizerMetrics:
          isFiniteNumber(row.total_return) &&
          isFiniteNumber(row.sharpe_ratio) &&
          isFiniteNumber(row.max_drawdown)
            ? {
                totalReturn: row.total_return,
                sharpeRatio: row.sharpe_ratio,
                maxDrawdown: row.max_drawdown,
              }
            : undefined,
      });

      onIndicatorsChange([nextIndicator]);
      setTradeLong(true);
      setTradeShort(true);
      setLongRule(nextLong);
      setShortRule(nextShort);
      setLongExitRule(nextLongExit);
      setShortExitRule(nextShortExit);
      toast.success("Quick Start applied regime signals with opposite-signal exit", {
        description:
          "Entry/exit rules match the optimizer's always-in-market model. Adjust on Step 2 if needed.",
        duration: 4500,
      });
      setCurrentStep(2);
      quickStartRunRef.current = true;
      setQuickStartPendingRun(true);
    } catch (err) {
      logger.warn("[StrategyLab] Quick Start refetch failed", err);
      const message = err instanceof Error ? err.message : "Request failed";
      toast.error("Could not load historical parameters", { description: message, duration: 4000 });
    } finally {
      setQuickStartFetching(false);
    }
  }, [
    isLoading,
    quickStartFetching,
    refetchHistoricalParams,
    symbol,
    timeframe,
    onIndicatorsChange,
    setTradeLong,
    setTradeShort,
    setLongRule,
    setShortRule,
    setLongExitRule,
    setShortExitRule,
    setTp,
    setSl,
    setOppositeSignal,
    setMaxHoldingCandles,
    setLookbackBarsInput,
    setCurrentStep,
  ]);

  useEffect(() => {
    if (!quickStartPendingRun) return;
    setQuickStartPendingRun(false);
    if (!quickStartRunRef.current) return;
    quickStartRunRef.current = false;
    executeBacktestFromState();
  }, [quickStartPendingRun, executeBacktestFromState]);

  return (
    <div className="flex h-full w-full flex-shrink-0 flex-col border-l border-border/50 bg-background">
      <div className="flex shrink-0 items-center gap-2 border-b border-border/50 px-4 py-3 text-left">
        <div className="flex min-w-0 flex-1 items-center gap-2 font-medium">
          <span className="flex shrink-0 items-center gap-2 whitespace-nowrap">
            <Beaker className="h-4 w-4 -rotate-90 text-primary" />
            Strategy Lab
          </span>
          {result && (
            <span
              className={cn(
                "rounded px-2 py-0.5 font-mono text-sm",
                isFiniteNumber(result.total_return)
                  ? result.total_return >= 0
                    ? "bg-bullish/20 text-bullish"
                    : "bg-bearish/20 text-bearish"
                  : "bg-secondary/40 text-muted-foreground",
              )}
            >
              {isFiniteNumber(result.total_return) ? formatSignedPct(result.total_return, 2) : "—"}
            </span>
          )}
        </div>
        <div className="flex shrink-0 items-center">
          <Tooltip>
            <TooltipTrigger asChild>
              <span className="inline-flex">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-8 gap-1.5 text-xs"
                  disabled={isLoading || !symbol.trim() || !timeframe.trim()}
                  onClick={() => void handleQuickStart()}
                >
                  {quickStartFetching ? (
                    <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin" />
                  ) : (
                    <Zap className="h-3.5 w-3.5 shrink-0" />
                  )}
                  Quick Start
                </Button>
              </span>
            </TooltipTrigger>
            <TooltipContent side="bottom" align="end" className="max-w-xs">
              {isLoading
                ? "Wait for the current backtest to finish."
                : !symbol.trim() || !timeframe.trim()
                  ? "Select a symbol and timeframe."
                  : "Fill strategy from historical analysis, add opposite-signal exits when enabled, and run the backtest."}
            </TooltipContent>
          </Tooltip>
        </div>
        <Button
          variant="ghost"
          size="sm"
          className="h-6 w-6 p-0"
          onClick={() => onOpenChange(false)}
        >
          <X className="h-3.5 w-3.5" />
        </Button>
      </div>

      <div className="flex flex-1 flex-col overflow-hidden">
        {/* Step indicator */}
        <div className="shrink-0 border-b border-border/50 px-4 py-2">
          <p className="text-sm font-medium text-muted-foreground">Step {currentStep} of 2</p>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto px-4 pb-4">
          {quickStartNoData && (
            <div className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-3">
              <div className="flex items-start justify-between gap-2">
                <div className="space-y-2">
                  <p className="text-sm font-medium text-amber-600 dark:text-amber-400">
                    No pre-tested parameters for {symbol} on {timeframe}
                  </p>
                  <p className="text-xs leading-relaxed text-muted-foreground">
                    We don&apos;t have historical analysis data for this stock yet. You can still
                    build a strategy yourself — here&apos;s how:
                  </p>
                  <ol className="list-inside list-decimal space-y-1 text-xs text-muted-foreground">
                    <li>
                      <strong>Add an indicator</strong> below (e.g. MA Crossover or MACD)
                    </li>
                    <li>
                      <strong>Set your parameters</strong> — try different fast/slow period
                      combinations
                    </li>
                    <li>
                      <strong>Define entry rules</strong> on Step 2 (buy when fast crosses above
                      slow, etc.)
                    </li>
                    <li>
                      <strong>Run Backtest</strong> to see how the strategy would have performed
                    </li>
                  </ol>
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  className="h-5 w-5 shrink-0 p-0 text-muted-foreground hover:text-foreground"
                  onClick={() => setQuickStartNoData(false)}
                  aria-label="Dismiss"
                >
                  <X className="h-3 w-3" />
                </Button>
              </div>
            </div>
          )}

          {/* Step 1: Lookback + Direction + Indicators (one page) */}
          {currentStep === 1 && (
            <div className="space-y-5">
              <div className="space-y-1.5">
                <h2 className="text-lg font-bold tracking-tight">Strategy setup</h2>
                <p className="text-sm text-muted-foreground">
                  Set lookback, choose direction(s), and add at least one indicator.
                </p>
              </div>
              {/* Lookback + Capital */}
              <div className="flex flex-wrap items-end gap-4">
                <div className="space-y-1">
                  <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                    Capital (USD)
                  </Label>
                  <Input
                    type="number"
                    min={0}
                    step={1000}
                    value={initialCapital}
                    onChange={(e) => {
                      const v = Number(e.target.value);
                      if (!Number.isFinite(v) || v < 0) return;
                      setInitialCapital(v);
                    }}
                    onKeyDown={(e) => {
                      if (e.key === "-" || e.key === "e" || e.key === "E") e.preventDefault();
                      if (e.key === "ArrowUp" || e.key === "ArrowDown") {
                        e.preventDefault();
                        const delta = e.key === "ArrowUp" ? 1000 : -1000;
                        setInitialCapital((prev) => Math.max(0, prev + delta));
                      }
                    }}
                    className="h-8 w-28 bg-background/50 font-mono text-sm"
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                    Asset
                  </Label>
                  <div className="flex h-8 w-24 items-center rounded border border-border/30 bg-background/50 px-2 font-mono text-sm text-muted-foreground">
                    {assetLabel}
                  </div>
                </div>
                <div className="space-y-1">
                  <Label
                    className="text-xs uppercase tracking-wide text-muted-foreground"
                    title="Limit backtest to last N bars (100–50000)."
                  >
                    Lookback Bars
                  </Label>
                  <Input
                    type="number"
                    min={100}
                    max={50000}
                    value={lookbackBarsInput}
                    onChange={(e) => {
                      const raw = e.target.value;
                      if (raw === "" || raw === "-") return;
                      const n = parseInt(raw, 10);
                      if (!Number.isFinite(n) || n < 0) return;
                      setLookbackBarsInput(raw);
                    }}
                    onKeyDown={(e) => {
                      if (e.key === "-" || e.key === "e" || e.key === "E") {
                        e.preventDefault();
                        return;
                      }
                      if (e.key === "ArrowUp" || e.key === "ArrowDown") {
                        e.preventDefault();
                        const current = parseInt(lookbackBarsInput, 10) || 100;
                        const delta = e.key === "ArrowUp" ? 100 : -100;
                        const newVal = Math.min(50000, Math.max(100, current + delta));
                        setLookbackBarsInput(String(newVal));
                      }
                    }}
                    placeholder="100"
                    className="h-8 w-28 bg-background/50 font-mono text-sm"
                    step={100}
                  />
                </div>
              </div>
              {/* Direction */}
              <div className="space-y-2">
                <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                  Direction
                </Label>
                <div className="flex flex-col gap-2">
                  <label className="flex cursor-pointer items-center gap-2">
                    <input
                      type="checkbox"
                      checked={tradeLong}
                      onChange={(e) => setTradeLong(e.target.checked)}
                      className="rounded border-border"
                    />
                    <span className="text-sm font-medium text-bullish">Buy (Long)</span>
                  </label>
                  <label className="flex cursor-pointer items-center gap-2">
                    <input
                      type="checkbox"
                      checked={tradeShort}
                      onChange={(e) => setTradeShort(e.target.checked)}
                      className="rounded border-border"
                    />
                    <span className="text-sm font-medium text-bearish">Short selling</span>
                  </label>
                </div>
              </div>
              {/* Indicators */}
              <div className="space-y-2">
                <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                  Indicators
                </Label>
                <IndicatorSelector
                  indicators={indicators}
                  onAdd={handleAddIndicator}
                  onRemove={handleRemoveIndicator}
                  onUpdate={handleUpdateIndicator}
                  maxIndicators={3}
                />
              </div>
            </div>
          )}

          {/* Step 2: Entry + exit conditions */}
          {currentStep === 2 && (
            <div className="space-y-6">
              <div className="space-y-4">
                <div className="space-y-1.5">
                  <h2 className="text-lg font-bold tracking-tight">Entry Rule</h2>
                  <p className="text-sm text-muted-foreground">
                    Set the logic for entering a trade. Add at least one condition per selected
                    direction.
                  </p>
                </div>
                <div
                  className={cn(
                    "grid gap-4",
                    tradeLong && tradeShort ? "grid-cols-1 lg:grid-cols-2" : "grid-cols-1",
                  )}
                >
                  {tradeLong && (
                    <div className="rounded-lg border border-border/30 bg-secondary/20 p-3">
                      <RuleBuilder
                        label="Buy"
                        labelColor="bullish"
                        rule={longRule}
                        indicators={indicators}
                        filterDirection="long"
                        onChange={setLongRule}
                        addConditionLabel="Add Buy Condition"
                        emptySlot={null}
                      />
                    </div>
                  )}
                  {tradeShort && (
                    <div className="rounded-lg border border-border/30 bg-secondary/20 p-3">
                      <RuleBuilder
                        label="Sell"
                        labelColor="bearish"
                        rule={shortRule}
                        indicators={indicators}
                        filterDirection="short"
                        onChange={setShortRule}
                        addConditionLabel="Add Sell Condition"
                        emptySlot={null}
                      />
                    </div>
                  )}
                </div>
              </div>
              <div className="space-y-4">
                <div className="space-y-1.5">
                  <h2 className="text-lg font-bold tracking-tight">Exit Rule</h2>
                  <p className="text-sm text-muted-foreground">
                    Set the logic for closing your positions. You can use take profit, stop loss,
                    indicator exit, or a time limit — at least one method is recommended.
                  </p>
                </div>
                <div className="rounded-lg border border-border/30 bg-secondary/20 p-3">
                  <ExitRuleBuilder
                    tp={tp}
                    sl={sl}
                    oppositeSignal={oppositeSignal}
                    onTpChange={setTp}
                    onSlChange={setSl}
                    onOppositeSignalChange={setOppositeSignal}
                    maxHoldingCandles={maxHoldingCandles}
                    onMaxHoldingChange={setMaxHoldingCandles}
                    indicatorExitSlot={
                      <div
                        className={cn(
                          "grid gap-4",
                          tradeLong && tradeShort ? "grid-cols-1 lg:grid-cols-2" : "grid-cols-1",
                        )}
                      >
                        {tradeLong && (
                          <div className="rounded-lg border border-border/30 bg-background/40 p-3">
                            <RuleBuilder
                              label="Close long"
                              labelColor="bearish"
                              rule={longExitRule}
                              indicators={indicators}
                              filterDirection="short"
                              onChange={setLongExitRule}
                              addConditionLabel="Add exit condition"
                              emptySlot={null}
                            />
                          </div>
                        )}
                        {tradeShort && (
                          <div className="rounded-lg border border-border/30 bg-background/40 p-3">
                            <RuleBuilder
                              label="Close short"
                              labelColor="bullish"
                              rule={shortExitRule}
                              indicators={indicators}
                              filterDirection="long"
                              onChange={setShortExitRule}
                              addConditionLabel="Add exit condition"
                              emptySlot={null}
                            />
                          </div>
                        )}
                      </div>
                    }
                  />
                </div>
              </div>
            </div>
          )}

          {result && (
            <div className="space-y-3 border-t border-border/50 pt-2">
              <p className="text-sm font-medium text-muted-foreground">Backtest results</p>
              {quickStartBanner && (
                <div className="rounded-md border border-border/40 bg-muted/20 px-2 py-1.5 text-[11px] leading-snug text-muted-foreground">
                  <div className="flex items-start gap-2">
                    <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 opacity-70" aria-hidden />
                    <div className="min-w-0 flex-1 space-y-1.5">
                      <p>
                        Parameters from historical analysis of {quickStartBanner.barsTested} bars (
                        {quickStartBanner.dateRangeLabel}). Strategy Lab re-runs with its trade
                        simulator — minor differences from the optimizer are expected. Past
                        performance does not indicate future results.
                      </p>
                      {quickStartBanner.optimizerMetrics && (
                        <div className="flex flex-wrap gap-x-3 gap-y-0.5 rounded border border-border/30 bg-background/30 px-2 py-1">
                          <span className="shrink-0 font-medium text-foreground/60">
                            Optimizer tested:
                          </span>
                          <span>
                            Return{" "}
                            <span
                              className={
                                quickStartBanner.optimizerMetrics.totalReturn >= 0
                                  ? "text-bullish"
                                  : "text-bearish"
                              }
                            >
                              {formatSignedPct(quickStartBanner.optimizerMetrics.totalReturn)}
                            </span>
                          </span>
                          <span>
                            Sharpe{" "}
                            <span className="text-foreground/80">
                              {quickStartBanner.optimizerMetrics.sharpeRatio.toFixed(2)}
                            </span>
                          </span>
                          <span>
                            Drawdown{" "}
                            <span className="text-bearish">
                              -{quickStartBanner.optimizerMetrics.maxDrawdown.toFixed(2)}%
                            </span>
                          </span>
                        </div>
                      )}
                    </div>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="h-5 w-5 shrink-0 p-0 text-muted-foreground hover:text-foreground"
                      onClick={() => setQuickStartBanner(null)}
                      aria-label="Dismiss historical analysis note"
                    >
                      <X className="h-3 w-3" />
                    </Button>
                  </div>
                </div>
              )}
              <BacktestResults result={result} symbol={symbol} assetClass={assetClass} />
            </div>
          )}
        </div>

        {/* Navigation: Back / Next / Run Backtest */}
        <div className="flex shrink-0 items-center justify-between gap-2 border-t border-border/50 px-4 py-3">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="text-sm"
            disabled={currentStep === 1}
            onClick={() => setCurrentStep((s) => (s > 1 ? ((s - 1) as 1 | 2) : s))}
          >
            Back
          </Button>
          <div className="flex items-center gap-2">
            {currentStep < 2 && (
              <Button
                type="button"
                size="sm"
                className="text-sm"
                disabled={!isStepComplete(currentStep)}
                onClick={() => {
                  if (!isStepComplete(currentStep)) return;
                  if (currentStep === 1) toast.success("Setup complete");
                  setCurrentStep((s) => (s < 2 ? ((s + 1) as 1 | 2) : s));
                }}
              >
                Next
              </Button>
            )}
            <Button
              type="button"
              size="sm"
              className="bg-primary text-sm hover:bg-primary/90"
              disabled={!canRunBacktest || isLoading}
              onClick={handleRunBacktest}
            >
              {isLoading ? (
                <>
                  <Loader2 className="mr-1.5 h-3 w-3 animate-spin" />
                  Running
                </>
              ) : (
                <>
                  <Play className="mr-1.5 h-3 w-3" />
                  Run Backtest
                </>
              )}
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
