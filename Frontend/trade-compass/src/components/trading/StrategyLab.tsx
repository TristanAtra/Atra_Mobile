import { useCallback, useMemo, type Dispatch, type SetStateAction } from "react";
import { toast } from "sonner";
import { Play, Loader2, TrendingUp, TrendingDown, Beaker, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  type BacktestResult,
  type AssetClass,
  type ChartIndicatorSync,
  type IndicatorConfig,
  type TradeRule,
  type MultiIndicatorBacktestParams,
  INDICATOR_SIGNALS,
  OPPOSITE_CONDITION,
} from "@/types/trading";
import { cn } from "@/lib/utils";
import { logger } from "@/lib/logger";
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
  /** When "Exit on Opposite Signal" is on: optional custom exit rules (else backend flips entry). */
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
  currentStep: 1 | 2 | 3;
  onCurrentStepChange: Dispatch<SetStateAction<1 | 2 | 3>>;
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

  // Helper: human-readable condition list for a rule (used for custom exit summary).
  const describeRuleLabels = useCallback(
    (rule: TradeRule): string | undefined => {
      if (!rule.conditions.length) return undefined;
      const labels: string[] = [];
      for (const c of rule.conditions) {
        const ind = indicators.find((i) => i.id === c.indicatorId);
        const sigs = ind ? INDICATOR_SIGNALS[ind.type as keyof typeof INDICATOR_SIGNALS] || [] : [];
        const sig = sigs.find((s) => s.value === c.condition);
        labels.push(sig ? sig.label : c.condition);
      }
      return labels.length > 0 ? labels.join(` ${rule.logic} `) : undefined;
    },
    [indicators],
  );

  // When "Exit on Opposite Signal" is on: show custom exit summary, or auto-flip-from-entry preview.
  const oppositeSignalDescs = useMemo(() => {
    const describeOppositeFromEntry = (entryRule: TradeRule): string | undefined => {
      if (!entryRule.conditions.length) return undefined;
      const labels: string[] = [];
      for (const c of entryRule.conditions) {
        const flipped = OPPOSITE_CONDITION[c.condition];
        if (!flipped) continue;
        const ind = indicators.find((i) => i.id === c.indicatorId);
        const sigs = ind ? INDICATOR_SIGNALS[ind.type as keyof typeof INDICATOR_SIGNALS] || [] : [];
        const sig = sigs.find((s) => s.value === flipped);
        labels.push(sig ? sig.label : flipped);
      }
      return labels.length > 0 ? labels.join(` ${entryRule.logic} `) : undefined;
    };
    if (!oppositeSignal) {
      return {
        longExit: undefined as string | undefined,
        shortExit: undefined as string | undefined,
      };
    }
    return {
      longExit:
        longExitRule.conditions.length > 0
          ? describeRuleLabels(longExitRule)
          : describeOppositeFromEntry(longRule),
      shortExit:
        shortExitRule.conditions.length > 0
          ? describeRuleLabels(shortExitRule)
          : describeOppositeFromEntry(shortRule),
    };
  }, [
    oppositeSignal,
    longRule,
    shortRule,
    longExitRule,
    shortExitRule,
    indicators,
    describeRuleLabels,
  ]);

  const isStepComplete = useCallback(
    (step: 1 | 2 | 3): boolean => {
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
        case 3:
          return true; // Exit optional; Run enabled when step 3 and steps 1–2 complete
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
  const syncChartIndicators = useCallback(() => {
    if (!onSyncAllIndicators) return;

    // Pass all indicator configs at once, clearing existing chart indicators
    onSyncAllIndicators({
      indicators,
      clearExisting: true,
    });
  }, [indicators, onSyncAllIndicators]);

  const handleRunBacktest = () => {
    // Validation with user feedback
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

    // Warn if no exit rules defined
    const hasAnyExit =
      tp !== null || sl !== null || oppositeSignal || maxHoldingCandles !== undefined;

    if (!hasAnyExit) {
      toast.warning("No exit rules defined", {
        description: "Trades may never close. Consider adding TP/SL or opposite signal exit.",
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

    syncChartIndicators();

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
  };

  return (
    <div className="flex h-full w-full flex-shrink-0 flex-col border-l border-border/50 bg-background">
      <div className="flex shrink-0 items-center gap-2 border-b border-border/50 px-4 py-3 text-left">
        <div className="flex flex-1 items-center gap-2 font-medium">
          <Beaker className="h-4 w-4 -rotate-90 text-primary" />
          Strategy Lab
          {indicators.length > 0 && (
            <span className="text-xs font-normal text-muted-foreground">
              {indicators.length} indicator{indicators.length !== 1 ? "s" : ""}
            </span>
          )}
          {result && (
            <span
              className={cn(
                "rounded px-2 py-0.5 font-mono text-xs",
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
          <p className="text-xs font-medium text-muted-foreground">Step {currentStep} of 3</p>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto px-4 pb-4">
          {/* Step 1: Lookback + Direction + Indicators (one page) */}
          {currentStep === 1 && (
            <div className="space-y-5">
              <p className="text-xs text-muted-foreground">
                Set lookback, choose direction(s), and add at least one indicator.
              </p>
              {/* Lookback + Capital */}
              <div className="flex flex-wrap items-end gap-4">
                <div className="space-y-1">
                  <Label className="text-[10px] uppercase text-muted-foreground">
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
                    className="h-8 w-28 bg-background/50 font-mono text-xs"
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-[10px] uppercase text-muted-foreground">Asset</Label>
                  <div className="flex h-8 w-24 items-center rounded border border-border/30 bg-background/50 px-2 font-mono text-xs text-muted-foreground">
                    {assetLabel}
                  </div>
                </div>
                <div className="space-y-1">
                  <Label
                    className="text-[10px] uppercase text-muted-foreground"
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
                    className="h-8 w-28 bg-background/50 font-mono text-xs"
                    step={100}
                  />
                </div>
              </div>
              {/* Direction */}
              <div className="space-y-2">
                <Label className="text-[10px] uppercase text-muted-foreground">Direction</Label>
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
                <Label className="text-[10px] uppercase text-muted-foreground">Indicators</Label>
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

          {/* Step 2: Entry conditions */}
          {currentStep === 2 && (
            <div className="space-y-4">
              <p className="text-xs text-muted-foreground">
                Define when to enter a position. Add at least one condition per selected direction.
              </p>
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
          )}

          {/* Step 3: Exit conditions + Run */}
          {currentStep === 3 && (
            <div className="space-y-4">
              <p className="text-xs text-muted-foreground">
                Define when to exit (TP, SL, indicator exit, or time limit). At least one is
                recommended.
              </p>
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
                  oppositeSignalDescLong={oppositeSignalDescs.longExit}
                  oppositeSignalDescShort={oppositeSignalDescs.shortExit}
                />
              </div>
              {oppositeSignal && (
                <div className="space-y-3">
                  <p className="text-xs text-muted-foreground">
                    Indicator exit (optional): choose signals explicitly. Leave empty to use the
                    automatic opposite of your entry conditions for that side.
                  </p>
                  <div
                    className={cn(
                      "grid gap-4",
                      tradeLong && tradeShort ? "grid-cols-1 lg:grid-cols-2" : "grid-cols-1",
                    )}
                  >
                    {tradeLong && (
                      <div className="rounded-lg border border-border/30 bg-secondary/20 p-3">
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
                      <div className="rounded-lg border border-border/30 bg-secondary/20 p-3">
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
                </div>
              )}
            </div>
          )}

          {result && (
            <div className="space-y-3 border-t border-border/50 pt-2">
              <p className="text-xs font-medium text-muted-foreground">Backtest results</p>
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
            className="text-xs"
            disabled={currentStep === 1}
            onClick={() => setCurrentStep((s) => (s > 1 ? ((s - 1) as 1 | 2 | 3) : s))}
          >
            Back
          </Button>
          <div className="flex items-center gap-2">
            {currentStep < 3 && (
              <Button
                type="button"
                size="sm"
                className="text-xs"
                disabled={!isStepComplete(currentStep)}
                onClick={() => {
                  if (!isStepComplete(currentStep)) return;
                  if (currentStep === 1) toast.success("Setup complete");
                  if (currentStep === 2) toast.success("Entry rules set");
                  setCurrentStep((s) => (s < 3 ? ((s + 1) as 1 | 2 | 3) : s));
                }}
              >
                Next
              </Button>
            )}
            <Button
              type="button"
              size="sm"
              className="bg-primary text-xs hover:bg-primary/90"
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
