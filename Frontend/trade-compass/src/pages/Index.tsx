import { useState, useCallback, useMemo, useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { track } from "@/lib/analytics";
import {
  FileText,
  LayoutList,
  LogOut,
  Plus,
  User,
  X,
  AlertTriangle,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import { AtraLogo } from "@/components/AtraLogo";
import { TradingChart } from "@/components/trading/TradingChart";
import { ControlBar } from "@/components/trading/ControlBar";
import { StrategyLab } from "@/components/trading/StrategyLab";
import { AIChat } from "@/components/trading/AIChat";
import { FullAnalysisPanel } from "@/components/trading/FullAnalysisPanel";
import { OnboardingModal } from "@/components/trading/OnboardingModal";
import { ChartLoadingOverlay } from "@/components/ui/chart-loading-overlay";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { useDeviceClass } from "@/hooks/use-mobile";

import { useQueryClient } from "@tanstack/react-query";
import { useMarketDataPaginated } from "@/hooks/useMarketDataPaginated";
import { useSwingLevelsBatch } from "@/hooks/useSwingLevels";
import { useDebouncedValue } from "@/hooks/useDebouncedValue";
import { useBacktest, useMultiIndicatorBacktest } from "@/hooks/useBacktest";
import { useLocalIndicators } from "@/hooks/useLocalIndicators";
import { useFullAnalysis } from "@/hooks/useFullAnalysis";
import { useUserAppState } from "@/hooks/useUserAppState";
import { useUserProfile } from "@/hooks/useUserProfile";
import { useAuth } from "@/contexts/AuthContext";
import type {
  Candle,
  ChartType,
  IndicatorType,
  BacktestResult,
  ChartIndicatorSync,
  MultiIndicatorBacktestParams,
  RsiChartParams,
  MacdChartParams,
  BollingerChartParams,
  EmaChartParams,
  SmaChartParams,
  DonchianChartParams,
  WilliamsChartParams,
  ObvChartParams,
  IndicatorConfig,
  AssetClass,
  TradeRule,
} from "@/types/trading";
import type { AIStrategyConfig } from "@/types/ai";
import { deriveExitStateFromAIExitRules } from "@/utils/aiStrategyMapping";
import type { SavedSymbol, UserAppStatePayload } from "@/types/userAppState";
import { MobileLayout } from "@/components/trading/MobileLayout";
import { MobileLineChart } from "@/components/trading/MobileLineChart";
import { syncStrategyIndicatorsWithChart } from "@/lib/chartIndicatorSync";
import { cn, fillNullOhlcWithNeighborMean } from "@/lib/utils";
import { toast } from "sonner";

// Symbol list for left panel (Phase 2: extend with more symbols later)
const SYMBOL_LIST = [
  { symbol: "GOOGL", name: "Alphabet" },
  { symbol: "AAPL", name: "Apple" },
  { symbol: "MSFT", name: "Microsoft" },
  { symbol: "AMZN", name: "Amazon" },
  { symbol: "META", name: "Meta Platforms" },
  { symbol: "AVGO", name: "Broadcom" },
  { symbol: "TSLA", name: "Tesla" },
  { symbol: "BRK.B", name: "Berkshire Hathaway" },
  { symbol: "LLY", name: "Eli Lilly" },
] as const;

// Simple asset class detection for Index page
const detectAssetClass = (symbol: string): AssetClass => {
  if (!symbol) return "stock";
  const normalized = symbol.trim().toUpperCase();
  if (normalized.startsWith("C:")) return "forex";
  if (normalized.startsWith("X:")) return "crypto";
  const clean = normalized.replace(/[^A-Z0-9.]/g, "");
  const alpha = clean.replace(/[^A-Z]/g, "");
  if (alpha.length === 6) {
    // Likely a forex pair (6 letters)
    const commonCurrencies = ["USD", "EUR", "GBP", "JPY", "AUD", "CAD", "CHF", "NZD"];
    const base = alpha.slice(0, 3);
    const quote = alpha.slice(3, 6);
    if (commonCurrencies.includes(base) || commonCurrencies.includes(quote)) {
      return "forex";
    }
  }
  return "stock";
};

const Index = () => {
  const device = useDeviceClass();
  const isCompact = device === "mobile" || device === "tablet";
  const [symbol, setSymbol] = useState("AAPL");
  const [timeframe, setTimeframe] = useState("1h");
  const assetClass = useMemo(() => detectAssetClass(symbol), [symbol]);
  const [activeIndicators, setActiveIndicators] = useState<IndicatorType[]>([]);
  const [isLabOpen, setIsLabOpen] = useState(false);
  const [isSymbolPanelOpen, setIsSymbolPanelOpen] = useState(false);
  const [backtestResult, setBacktestResult] = useState<BacktestResult | null>(null);
  const [isAIPanelOpen, setIsAIPanelOpen] = useState(false);
  const [isFullAnalysisPanelOpen, setIsFullAnalysisPanelOpen] = useState(false);
  const fullAnalysisMutation = useFullAnalysis();

  // Chart loading overlay state - blocks UI during symbol/timeframe changes
  const [isChartTransitioning, setIsChartTransitioning] = useState(false);
  const [loadingMessage, setLoadingMessage] = useState("Loading chart data...");
  const transitionStartRef = useRef(0);

  // S/R adjustment state
  const [supportOffset, setSupportOffset] = useState(0);
  const [resistanceOffset, setResistanceOffset] = useState(0);
  const [sensitivity, setSensitivity] = useState(0.5);
  const [showSRLines, setShowSRLines] = useState(false);

  // Custom indicator params from Strategy Lab sync
  const [rsiParams, setRsiParams] = useState<RsiChartParams>({
    period: 14,
    overbought: 70,
    oversold: 30,
  });
  const [macdParams, setMacdParams] = useState<MacdChartParams>({ fast: 12, slow: 26, signal: 9 });
  const [bollingerParams, setBollingerParams] = useState<BollingerChartParams>({
    period: 20,
    std: 2,
  });
  const [emaParams, setEmaParams] = useState<EmaChartParams>({ fast: 12, slow: 26 });
  const [smaParams, setSmaParams] = useState<SmaChartParams>({ fast: 10, slow: 20 });
  const [atrParams, setAtrParams] = useState<{ period: number }>({ period: 14 });
  const [donchianParams, setDonchianParams] = useState<DonchianChartParams>({ period: 20 });
  const [williamsParams, setWilliamsParams] = useState<WilliamsChartParams>({
    period: 14,
    oversold: -80,
    overbought: -20,
  });
  const [obvParams, setObvParams] = useState<ObvChartParams>({});

  // Unified indicators state - single source of truth for Strategy Lab
  const [strategyIndicators, setStrategyIndicators] = useState<IndicatorConfig[]>([]);

  // Strategy Lab settings (lifted here so they persist across tab switches / refreshes)
  const createEmptyRule = (): TradeRule => ({ conditions: [], logic: "AND" });
  const [longRule, setLongRule] = useState<TradeRule>(createEmptyRule());
  const [shortRule, setShortRule] = useState<TradeRule>(createEmptyRule());
  const [longExitRule, setLongExitRule] = useState<TradeRule>(createEmptyRule());
  const [shortExitRule, setShortExitRule] = useState<TradeRule>(createEmptyRule());
  const [tradeLong, setTradeLong] = useState(true);
  const [tradeShort, setTradeShort] = useState(false);
  const [initialCapital, setInitialCapital] = useState(10000);
  const [lookbackBarsInput, setLookbackBarsInput] = useState<string>("100");
  const [tp, setTp] = useState<number | null>(null);
  const [sl, setSl] = useState<number | null>(null);
  const [oppositeSignal, setOppositeSignal] = useState(false);
  const [maxHoldingCandles, setMaxHoldingCandles] = useState<number | undefined>(undefined);
  const [strategyStep, setStrategyStep] = useState<1 | 2>(1);

  // User's saved symbols for the symbol panel (persisted in user_app_state)
  const [savedSymbols, setSavedSymbols] = useState<SavedSymbol[]>([]);
  // Chart display type (candlestick, bar, or line)
  const [chartType, setChartType] = useState<ChartType>("candlestick");
  // Chart scroll/pan position (persisted so it restores when tab back in)
  const [chartVisibleRange, setChartVisibleRange] = useState<{ from: number; to: number } | null>(
    null,
  );

  // Ref to prevent infinite sync loops between header S/R toggle and Strategy Lab
  const srSyncingFromHeaderRef = useRef(false);

  // Track whether user app state has been hydrated (prevents wasted initial fetch with default symbol)
  const [isHydrated, setIsHydrated] = useState(false);

  // User app state: load from Supabase, save on visibility change / logout
  const {
    payload: loadedPayload,
    loading: loadingAppState,
    save: saveAppState,
  } = useUserAppState();

  // User trading profile for AI personalization
  const { profile: userProfile, isLoading: isLoadingProfile, saveProfile } = useUserProfile();
  const [isOnboardingOpen, setIsOnboardingOpen] = useState(false);

  const { signOut } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const hasHydratedFromPayloadRef = useRef(false);
  const stateToSaveRef = useRef<UserAppStatePayload>({});

  // API Hooks - Using paginated hook for lazy loading support
  const {
    data: apiCandles,
    isLoading: isLoadingCandles,
    isLoadingMore,
    isError: isCandlesError,
    loadMoreData,
    hasReachedEnd,
  } = useMarketDataPaginated(symbol, timeframe, isHydrated);
  const backtestMutation = useBacktest();
  const multiBacktestMutation = useMultiIndicatorBacktest();

  // Only use real API data; fill null OHLC with mean of neighbors for chart/indicators
  const candles = useMemo(() => {
    if (!apiCandles || apiCandles.length === 0) return [];
    return fillNullOhlcWithNeighborMean(apiCandles);
  }, [apiCandles, symbol, timeframe]);

  const showLoading = isLoadingCandles && (!apiCandles || apiCandles.length === 0);
  // Show error state when API failed and no data is available
  const showError = isCandlesError && candles.length === 0 && !isLoadingCandles;

  // Retry fetching market data after an error
  const handleRetryFetch = useCallback(() => {
    queryClient.invalidateQueries({ queryKey: ["marketData", symbol, timeframe] });
  }, [queryClient, symbol, timeframe]);

  // ── Overlay dismissal logic ──────────────────────────────────────────
  // Two effects:
  //  1) When loading finishes → dismiss after a minimum display time
  //  2) Safety timeout → dismiss after 15 s no matter what
  //
  // This does NOT depend on apiCandles (which retains stale data from the
  // previous symbol and would dismiss the overlay instantly).

  // Effect 1: Dismiss when React Query is no longer loading
  useEffect(() => {
    if (!isChartTransitioning) return; // overlay not active
    if (isLoadingCandles) return; // still fetching – keep overlay

    // Data is ready. Ensure user sees the overlay for at least 800 ms.
    const elapsed = Date.now() - transitionStartRef.current;
    const MIN_DISPLAY_MS = 800;
    const remaining = Math.max(0, MIN_DISPLAY_MS - elapsed);

    const timer = setTimeout(() => {
      setIsChartTransitioning(false);
    }, remaining + 150); // +150 ms so the chart has time to render

    return () => clearTimeout(timer);
  }, [isChartTransitioning, isLoadingCandles]);

  // Effect 2: Safety fallback – never leave the overlay stuck
  useEffect(() => {
    if (!isChartTransitioning) return;

    const safety = setTimeout(() => {
      setIsChartTransitioning(false);
    }, 15_000);

    return () => clearTimeout(safety);
  }, [isChartTransitioning]);

  // Get oldest candle timestamp to fetch swing levels for full data range
  const oldestTimestamp = useMemo(() => {
    if (candles && candles.length > 0) {
      return candles[0].time;
    }
    return undefined;
  }, [candles]);

  // Debounce so loading older data doesn't trigger S/R refetch on every chunk (Phase 3)
  const oldestForLevels = useDebouncedValue(oldestTimestamp, 450);
  const { data: batchLevels, isError: isLevelsError } = useSwingLevelsBatch(
    symbol,
    timeframe,
    oldestForLevels,
    showSRLines,
  );

  // Accumulate S/R levels per sensitivity across pagination fetches so older levels don't vanish.
  // Key: "symbol|timeframe" — reset when either changes. Values: Map<sensitivity, SwingLevel[]>
  const accumulatedBatchRef = useRef<Record<string, import("@/types/trading").SwingLevel[]>>({});
  const batchKeyRef = useRef("");

  const swingLevels = useMemo(() => {
    const key = `${symbol}|${timeframe}`;
    if (key !== batchKeyRef.current) {
      accumulatedBatchRef.current = {};
      batchKeyRef.current = key;
    }

    if (batchLevels && !isLevelsError) {
      for (const sensKey of Object.keys(batchLevels)) {
        const incoming = batchLevels[sensKey] ?? [];
        const existing = accumulatedBatchRef.current[sensKey] ?? [];
        const merged = [...existing];

        for (const lvl of incoming) {
          const isDuplicate = merged.some(
            (e) =>
              e.type === lvl.type &&
              Math.abs(e.price - lvl.price) / Math.max(e.price, 1) < 0.003 &&
              e.start_ts <= lvl.end_ts &&
              lvl.start_ts <= e.end_ts,
          );
          if (!isDuplicate) {
            merged.push(lvl);
          }
        }
        accumulatedBatchRef.current[sensKey] = merged;
      }
    }

    return accumulatedBatchRef.current[sensitivity.toFixed(1)] ?? [];
  }, [batchLevels, isLevelsError, symbol, timeframe, sensitivity]);

  const indicatorRange = useMemo(() => {
    if (!candles || candles.length === 0) return undefined;
    return {
      from: candles[0].time,
      to: candles[candles.length - 1].time,
    };
  }, [candles]);

  // Hydrate state from persisted payload once when it loads (only mark hydrated after applying payload so late auth doesn't skip restore)
  // IMPORTANT: setIsHydrated(true) is batched with the symbol/timeframe setters so the
  // first useQuery fires with the correct (restored) symbol, avoiding a wasted fetch.
  useEffect(() => {
    if (loadingAppState || hasHydratedFromPayloadRef.current) return;
    const p = loadedPayload;
    if (p) {
      if (p.symbol != null) setSymbol(p.symbol);
      if (p.timeframe != null) setTimeframe(p.timeframe);
      if (p.strategyIndicators != null && Array.isArray(p.strategyIndicators))
        setStrategyIndicators(p.strategyIndicators);
      if (p.supportOffset != null) setSupportOffset(p.supportOffset);
      if (p.resistanceOffset != null) setResistanceOffset(p.resistanceOffset);
      if (p.sensitivity != null) {
        setSensitivity(p.sensitivity);
      }
      if (p.showSRLines != null) setShowSRLines(p.showSRLines);
      if (p.savedSymbols != null && Array.isArray(p.savedSymbols)) setSavedSymbols(p.savedSymbols);
      if (p.isLabOpen != null) setIsLabOpen(p.isLabOpen);
      if (p.isSymbolPanelOpen != null) setIsSymbolPanelOpen(p.isSymbolPanelOpen);
      if (p.isAIPanelOpen != null) setIsAIPanelOpen(p.isAIPanelOpen);
      if (p.chartType != null) setChartType(p.chartType);
      if (
        p.chartVisibleRange != null &&
        typeof p.chartVisibleRange.from === "number" &&
        typeof p.chartVisibleRange.to === "number"
      ) {
        setChartVisibleRange({ from: p.chartVisibleRange.from, to: p.chartVisibleRange.to });
      }
      // Strategy Lab settings
      if (p.longRule != null) setLongRule(p.longRule);
      if (p.shortRule != null) setShortRule(p.shortRule);
      if (p.longExitRule != null) setLongExitRule(p.longExitRule);
      if (p.shortExitRule != null) setShortExitRule(p.shortExitRule);
      if (p.tradeLong != null) setTradeLong(p.tradeLong);
      if (p.tradeShort != null) setTradeShort(p.tradeShort);
      if (p.initialCapital != null) setInitialCapital(p.initialCapital);
      if (p.lookbackBars != null) setLookbackBarsInput(p.lookbackBars);
      if (p.tp !== undefined) setTp(p.tp);
      if (p.sl !== undefined) setSl(p.sl);
      if (p.oppositeSignal != null) setOppositeSignal(p.oppositeSignal);
      if (p.maxHoldingCandles !== undefined) setMaxHoldingCandles(p.maxHoldingCandles);
      if (p.strategyStep != null) {
        // Persisted "3" was the old exit-only step; entry and exit now share step 2.
        setStrategyStep(p.strategyStep === 3 ? 2 : p.strategyStep);
      }
    }
    // Mark hydration complete (even if no payload — defaults are fine)
    // Batched with state setters above so the first query fires with the correct symbol.
    hasHydratedFromPayloadRef.current = true;
    setIsHydrated(true);
  }, [loadingAppState, loadedPayload]);

  // Show onboarding modal once when user has no profile and hasn't dismissed it
  useEffect(() => {
    if (loadingAppState || isLoadingProfile) return;
    if (loadedPayload?.onboarding_dismissed) return;
    if (userProfile !== null) return;
    setIsOnboardingOpen(true);
  }, [loadingAppState, isLoadingProfile, loadedPayload?.onboarding_dismissed, userProfile]);

  // Keep ref updated for save on visibility change / logout
  useEffect(() => {
    stateToSaveRef.current = {
      symbol,
      timeframe,
      savedSymbols,
      strategyIndicators,
      supportOffset,
      resistanceOffset,
      sensitivity,
      showSRLines,
      isLabOpen,
      isSymbolPanelOpen,
      isAIPanelOpen,
      chartType,
      chartVisibleRange: chartVisibleRange ?? undefined,
      longRule,
      shortRule,
      longExitRule,
      shortExitRule,
      tradeLong,
      tradeShort,
      initialCapital,
      lookbackBars: lookbackBarsInput,
      tp,
      sl,
      oppositeSignal,
      maxHoldingCandles,
      strategyStep,
    };
  }, [
    symbol,
    timeframe,
    savedSymbols,
    strategyIndicators,
    supportOffset,
    resistanceOffset,
    sensitivity,
    showSRLines,
    isLabOpen,
    isSymbolPanelOpen,
    isAIPanelOpen,
    chartType,
    chartVisibleRange,
    longRule,
    shortRule,
    longExitRule,
    shortExitRule,
    tradeLong,
    tradeShort,
    initialCapital,
    lookbackBarsInput,
    tp,
    sl,
    oppositeSignal,
    maxHoldingCandles,
    strategyStep,
  ]);

  // Save state when user hides tab or closes window
  useEffect(() => {
    const handleVisibilityChange = () => {
      if (document.visibilityState === "hidden") {
        saveAppState(stateToSaveRef.current).catch(() => {});
      }
    };
    document.addEventListener("visibilitychange", handleVisibilityChange);
    return () => document.removeEventListener("visibilitychange", handleVisibilityChange);
  }, [saveAppState]);

  // Compute indicator data locally from candles (no backend indicator API calls)
  const { data: indicatorData } = useLocalIndicators(
    activeIndicators,
    candles,
    {
      sma: smaParams,
      rsi: rsiParams,
      macd: macdParams,
      bollinger: bollingerParams,
      ema: emaParams,
      atr: atrParams,
      donchian: donchianParams,
      williams: williamsParams,
      obv: obvParams,
    },
    indicatorRange,
  );

  const handleSymbolChange = useCallback(
    (newSymbol: string) => {
      if (newSymbol === symbol) return; // No change, skip
      track("symbol_changed", { symbol: newSymbol });

      // Show loading overlay immediately – record timestamp for minimum display
      transitionStartRef.current = Date.now();
      setIsChartTransitioning(true);
      setLoadingMessage(`Loading ${newSymbol} chart...`);

      setSymbol(newSymbol);
      setShowSRLines(false); // Force S/R off so user turns it on after new chart is ready
      setBacktestResult(null);
      setChartVisibleRange(null); // Different symbol => don't restore old range
    },
    [symbol],
  );

  const handleTimeframeChange = useCallback(
    (newTimeframe: string) => {
      if (newTimeframe === timeframe) return; // No change, skip
      track("timeframe_changed", { timeframe: newTimeframe });

      // Show loading overlay immediately – record timestamp for minimum display
      transitionStartRef.current = Date.now();
      setIsChartTransitioning(true);
      setLoadingMessage(`Loading ${symbol} ${newTimeframe.toUpperCase()} chart...`);

      setTimeframe(newTimeframe);
      setShowSRLines(false); // Force S/R off so user turns it on after new chart is ready
      setBacktestResult(null);
      setChartVisibleRange(null); // Different timeframe => don't restore old range
    },
    [timeframe, symbol],
  );

  const handleRunBacktest = useCallback(
    async (params: MultiIndicatorBacktestParams) => {
      track("backtest_started", {
        symbol: params.symbol,
        timeframe: params.timeframe,
        indicators: params.indicators?.map((i: { type: string }) => i.type) ?? [],
      });
      try {
        const raw = await multiBacktestMutation.mutateAsync(params);
        const result = {
          ...raw,
          trades: Array.isArray(raw?.trades) ? raw.trades : [],
        };
        setBacktestResult(result);
        track("backtest_completed", {
          symbol: params.symbol,
          trades: result.trades?.length ?? 0,
        });
        toast.success("Backtest complete", {
          description: `${result.trades?.length ?? 0} trades executed`,
          duration: 2000,
        });
      } catch (error) {
        console.error("Backtest failed:", error);
        toast.error("Backtest failed", {
          description: "Backend unavailable. Please try again later.",
          duration: 4000,
        });
        setBacktestResult(null);
      }
    },
    [multiBacktestMutation],
  );

  // Symbol panel: add current symbol to saved list and persist
  const handleAddCurrentSymbol = useCallback(() => {
    const name = SYMBOL_LIST.find((s) => s.symbol === symbol)?.name ?? symbol;
    if (savedSymbols.some((s) => s.symbol === symbol)) return;
    const nextList = [...savedSymbols, { symbol, name }];
    setSavedSymbols(nextList);
    saveAppState({ ...stateToSaveRef.current, savedSymbols: nextList }).catch(() => {});
    toast.success("Symbol saved", { description: `${symbol} added to your list` });
  }, [symbol, savedSymbols, saveAppState]);

  // Symbol panel: remove symbol from saved list and persist
  const handleRemoveSymbol = useCallback(
    (sym: string) => {
      const nextList = savedSymbols.filter((s) => s.symbol !== sym);
      setSavedSymbols(nextList);
      saveAppState({ ...stateToSaveRef.current, savedSymbols: nextList }).catch(() => {});
    },
    [savedSymbols, saveAppState],
  );

  // Star toggle: save current symbol or unsave if already saved
  const handleToggleSaveSymbol = useCallback(() => {
    if (savedSymbols.some((s) => s.symbol === symbol)) {
      handleRemoveSymbol(symbol);
      toast.success("Symbol removed", { description: `${symbol} removed from your list` });
    } else {
      handleAddCurrentSymbol();
    }
  }, [symbol, savedSymbols, handleAddCurrentSymbol, handleRemoveSymbol]);

  const handleOnboardingComplete = useCallback(
    async (profile: import("@/types/userProfile").UserProfile) => {
      setIsOnboardingOpen(false);
      await saveProfile(profile).catch(() => {});
      await saveAppState({ ...stateToSaveRef.current, onboarding_dismissed: true }).catch(() => {});
    },
    [saveProfile, saveAppState],
  );

  const handleOnboardingSkip = useCallback(
    async (profile: import("@/types/userProfile").UserProfile) => {
      setIsOnboardingOpen(false);
      if (Object.keys(profile).length > 0) {
        await saveProfile(profile).catch(() => {});
      }
      await saveAppState({ ...stateToSaveRef.current, onboarding_dismissed: true }).catch(() => {});
    },
    [saveProfile, saveAppState],
  );

  // Log out: save current state, then sign out and redirect to landing
  const handleLogout = useCallback(async () => {
    track("logged_out");
    const payload: UserAppStatePayload = {
      ...stateToSaveRef.current,
      symbol,
      timeframe,
      savedSymbols,
      strategyIndicators,
      supportOffset,
      resistanceOffset,
      sensitivity,
      showSRLines,
      longRule,
      shortRule,
      longExitRule,
      shortExitRule,
      tradeLong,
      tradeShort,
      initialCapital,
      lookbackBars: lookbackBarsInput,
      tp,
      sl,
      oppositeSignal,
      maxHoldingCandles,
      strategyStep,
    };
    try {
      await saveAppState(payload);
    } finally {
      await signOut();
      navigate("/");
    }
  }, [
    symbol,
    timeframe,
    savedSymbols,
    strategyIndicators,
    supportOffset,
    resistanceOffset,
    sensitivity,
    showSRLines,
    longRule,
    shortRule,
    longExitRule,
    shortExitRule,
    tradeLong,
    tradeShort,
    initialCapital,
    lookbackBarsInput,
    tp,
    sl,
    oppositeSignal,
    maxHoldingCandles,
    strategyStep,
    saveAppState,
    signOut,
    navigate,
  ]);

  // Bidirectional sync: Header S/R toggle → Strategy Lab
  // When user toggles S/R in header, add/remove 'sr' indicator from strategyIndicators
  useEffect(() => {
    const hasSr = strategyIndicators.some((i) => i.type === "sr");

    if (showSRLines && !hasSr) {
      // User enabled S/R in header - add to Strategy Lab
      srSyncingFromHeaderRef.current = true;
      const newSr: IndicatorConfig = {
        id: `sr-${Date.now()}`,
        type: "sr",
        label: "Support/Resistance",
        params: { sensitivity, style: "breakout" },
      };
      setStrategyIndicators((prev) => [...prev, newSr]);
      // Reset flag after state update
      Promise.resolve().then(() => {
        srSyncingFromHeaderRef.current = false;
      });
    } else if (!showSRLines && hasSr) {
      // User disabled S/R in header - remove from Strategy Lab
      srSyncingFromHeaderRef.current = true;
      setStrategyIndicators((prev) => prev.filter((i) => i.type !== "sr"));
      Promise.resolve().then(() => {
        srSyncingFromHeaderRef.current = false;
      });
    } else if (showSRLines && hasSr) {
      // Update existing S/R indicator sensitivity when sensitivity changes
      srSyncingFromHeaderRef.current = true;
      setStrategyIndicators((prev) =>
        prev.map((ind) =>
          ind.type === "sr" ? { ...ind, params: { ...ind.params, sensitivity } } : ind,
        ),
      );
      Promise.resolve().then(() => {
        srSyncingFromHeaderRef.current = false;
      });
    }
  }, [showSRLines, sensitivity]);

  // Bidirectional sync: Strategy Lab indicators → Chart params
  useEffect(() => {
    // Skip if this update was triggered by header S/R toggle to prevent loops
    if (srSyncingFromHeaderRef.current) return;

    strategyIndicators.forEach((ind) => {
      switch (ind.type) {
        case "rsi":
          setRsiParams({
            period: ind.params.rsi_period ?? 14,
            overbought: ind.params.overbought ?? 70,
            oversold: ind.params.oversold ?? 30,
          });
          setActiveIndicators((prev) => (prev.includes("rsi") ? prev : [...prev, "rsi"]));
          break;
        case "macd":
          setMacdParams({
            fast: ind.params.fast_ema ?? 12,
            slow: ind.params.slow_ema ?? 26,
            signal: ind.params.signal_period ?? 9,
          });
          setActiveIndicators((prev) => (prev.includes("macd") ? prev : [...prev, "macd"]));
          break;
        case "boll":
          setBollingerParams({
            period: ind.params.bb_period ?? 20,
            std: ind.params.bb_std ?? 2,
          });
          setActiveIndicators((prev) =>
            prev.includes("bollinger") ? prev : [...prev, "bollinger"],
          );
          break;
        case "ema":
          setEmaParams({
            fast: ind.params.fast_period ?? 12,
            slow: ind.params.slow_period ?? 26,
          });
          setActiveIndicators((prev) => (prev.includes("ema") ? prev : [...prev, "ema"]));
          break;
        case "atr":
          setAtrParams({
            period: ind.params.atr_period ?? 14,
          });
          setActiveIndicators((prev) => (prev.includes("atr") ? prev : [...prev, "atr"]));
          break;
        case "donchian":
          setDonchianParams({
            period: ind.params.dc_period ?? 20,
          });
          setActiveIndicators((prev) => (prev.includes("donchian") ? prev : [...prev, "donchian"]));
          break;
        case "williams":
          setWilliamsParams({
            period: ind.params.wr_period ?? 14,
            oversold: ind.params.oversold ?? -80,
            overbought: ind.params.overbought ?? -20,
          });
          setActiveIndicators((prev) => (prev.includes("williams") ? prev : [...prev, "williams"]));
          break;
        case "obv":
          setObvParams({});
          setActiveIndicators((prev) => (prev.includes("obv") ? prev : [...prev, "obv"]));
          break;
        case "sr":
          setShowSRLines(true);
          // Only sync sensitivity from Strategy Lab if not actively being set from header
          // This prevents the slider from fighting with Strategy Lab updates
          break;
        case "ma":
          setSmaParams({
            fast: ind.params.fast_period ?? 10,
            slow: ind.params.slow_period ?? 20,
          });
          setActiveIndicators((prev) => (prev.includes("sma") ? prev : [...prev, "sma"]));
          break;
      }
    });

    // Remove chart indicators that are no longer in strategyIndicators
    const hasRsi = strategyIndicators.some((i) => i.type === "rsi");
    const hasMacd = strategyIndicators.some((i) => i.type === "macd");
    const hasBoll = strategyIndicators.some((i) => i.type === "boll");
    const hasSr = strategyIndicators.some((i) => i.type === "sr");
    const hasMa = strategyIndicators.some((i) => i.type === "ma");
    const hasEma = strategyIndicators.some((i) => i.type === "ema");
    const hasAtr = strategyIndicators.some((i) => i.type === "atr");
    const hasDonchian = strategyIndicators.some((i) => i.type === "donchian");
    const hasWilliams = strategyIndicators.some((i) => i.type === "williams");
    const hasObv = strategyIndicators.some((i) => i.type === "obv");

    if (!hasRsi) {
      setActiveIndicators((prev) => prev.filter((i) => i !== "rsi"));
    }
    if (!hasMacd) {
      setActiveIndicators((prev) => prev.filter((i) => i !== "macd"));
    }
    if (!hasBoll) {
      setActiveIndicators((prev) => prev.filter((i) => i !== "bollinger"));
    }
    if (!hasEma) {
      setActiveIndicators((prev) => prev.filter((i) => i !== "ema"));
    }
    if (!hasMa) {
      setActiveIndicators((prev) => prev.filter((i) => i !== "sma"));
    }
    if (!hasAtr) {
      setActiveIndicators((prev) => prev.filter((i) => i !== "atr"));
    }
    if (!hasDonchian) {
      setActiveIndicators((prev) => prev.filter((i) => i !== "donchian"));
    }
    if (!hasWilliams) {
      setActiveIndicators((prev) => prev.filter((i) => i !== "williams"));
    }
    if (!hasObv) {
      setActiveIndicators((prev) => prev.filter((i) => i !== "obv"));
    }
    if (!hasSr) {
      setShowSRLines(false);
    }
  }, [strategyIndicators]);

  // Bidirectional sync: Chart RSI params → Strategy Lab
  useEffect(() => {
    setStrategyIndicators((prev) =>
      prev.map((ind) => {
        if (ind.type === "rsi") {
          return {
            ...ind,
            params: {
              ...ind.params,
              rsi_period: rsiParams.period,
              overbought: rsiParams.overbought,
              oversold: rsiParams.oversold,
            },
          };
        }
        return ind;
      }),
    );
  }, [rsiParams]);

  // Bidirectional sync: Chart MACD params → Strategy Lab
  useEffect(() => {
    setStrategyIndicators((prev) =>
      prev.map((ind) => {
        if (ind.type === "macd") {
          return {
            ...ind,
            params: {
              ...ind.params,
              fast_ema: macdParams.fast,
              slow_ema: macdParams.slow,
              signal_period: macdParams.signal,
            },
          };
        }
        return ind;
      }),
    );
  }, [macdParams]);

  // Bidirectional sync: Chart Bollinger params → Strategy Lab
  useEffect(() => {
    setStrategyIndicators((prev) =>
      prev.map((ind) => {
        if (ind.type === "boll") {
          return {
            ...ind,
            params: {
              ...ind.params,
              bb_period: bollingerParams.period,
              bb_std: bollingerParams.std,
            },
          };
        }
        return ind;
      }),
    );
  }, [bollingerParams]);

  // Bidirectional sync: Chart S/R sensitivity → Strategy Lab
  useEffect(() => {
    setStrategyIndicators((prev) =>
      prev.map((ind) => {
        if (ind.type === "sr") {
          return {
            ...ind,
            params: {
              ...ind.params,
              sensitivity,
            },
          };
        }
        return ind;
      }),
    );
  }, [sensitivity]);

  // Bidirectional sync: Chart SMA params → Strategy Lab
  useEffect(() => {
    setStrategyIndicators((prev) =>
      prev.map((ind) => {
        if (ind.type === "ma") {
          return {
            ...ind,
            params: {
              ...ind.params,
              fast_period: smaParams.fast,
              slow_period: smaParams.slow,
            },
          };
        }
        return ind;
      }),
    );
  }, [smaParams]);

  // Full sync: Replace all chart indicators with Strategy Lab configuration
  const handleSyncAllIndicators = useCallback((sync: ChartIndicatorSync) => {
    if (sync.clearExisting) {
      // Clear all existing chart indicators
      setActiveIndicators([]);
      setShowSRLines(false);
    }

    const indicatorNames: string[] = [];

    sync.indicators.forEach((ind) => {
      switch (ind.type) {
        case "ma":
          // Enable SMA crossover overlay (fast/slow periods)
          setActiveIndicators((prev) => [...prev.filter((i) => i !== "sma"), "sma"]);
          setSmaParams({
            fast: ind.params.fast_period ?? 10,
            slow: ind.params.slow_period ?? 20,
          });
          indicatorNames.push(`SMA(${ind.params.fast_period}/${ind.params.slow_period})`);
          break;

        case "ema":
          // Enable EMA crossover overlay (fast/slow periods)
          setActiveIndicators((prev) => [...prev.filter((i) => i !== "ema"), "ema"]);
          setEmaParams({
            fast: ind.params.fast_period ?? 12,
            slow: ind.params.slow_period ?? 26,
          });
          indicatorNames.push(`EMA(${ind.params.fast_period}/${ind.params.slow_period})`);
          break;

        case "rsi":
          // Enable RSI with custom params
          setActiveIndicators((prev) => [...prev.filter((i) => i !== "rsi"), "rsi"]);
          setRsiParams({
            period: ind.params.rsi_period!,
            overbought: ind.params.overbought!,
            oversold: ind.params.oversold!,
          });
          indicatorNames.push(`RSI(${ind.params.rsi_period})`);
          break;

        case "sr":
          // Show S/R lines with custom sensitivity (clamped to 0.1–1)
          const srSens = Math.max(0.1, Math.min(1, ind.params.sensitivity ?? 0.5));
          setShowSRLines(true);
          setSensitivity(srSens);
          indicatorNames.push(`S/R(${srSens})`);
          break;

        case "macd":
          // Enable MACD with custom params
          setActiveIndicators((prev) => [...prev.filter((i) => i !== "macd"), "macd"]);
          setMacdParams({
            fast: ind.params.fast_ema!,
            slow: ind.params.slow_ema!,
            signal: ind.params.signal_period!,
          });
          indicatorNames.push(
            `MACD(${ind.params.fast_ema}/${ind.params.slow_ema}/${ind.params.signal_period})`,
          );
          break;

        case "boll":
          // Enable Bollinger Bands with custom params
          setActiveIndicators((prev) => [...prev.filter((i) => i !== "bollinger"), "bollinger"]);
          setBollingerParams({
            period: ind.params.bb_period!,
            std: ind.params.bb_std!,
          });
          indicatorNames.push(`BB(${ind.params.bb_period})`);
          break;

        case "atr":
          // Enable ATR with custom params
          setActiveIndicators((prev) => [...prev.filter((i) => i !== "atr"), "atr"]);
          setAtrParams({
            period: ind.params.atr_period ?? 14,
          });
          indicatorNames.push(`ATR(${ind.params.atr_period})`);
          break;

        case "donchian":
          // Enable Donchian Channels with custom params
          setActiveIndicators((prev) => [...prev.filter((i) => i !== "donchian"), "donchian"]);
          setDonchianParams({
            period: ind.params.dc_period ?? 20,
          });
          indicatorNames.push(`Donchian(${ind.params.dc_period})`);
          break;

        case "williams":
          // Enable Williams %R with custom params
          setActiveIndicators((prev) => [...prev.filter((i) => i !== "williams"), "williams"]);
          setWilliamsParams({
            period: ind.params.wr_period ?? 14,
            oversold: ind.params.oversold ?? -80,
            overbought: ind.params.overbought ?? -20,
          });
          indicatorNames.push(`Williams %R(${ind.params.wr_period})`);
          break;
        case "obv":
          // Enable OBV (no params needed)
          setActiveIndicators((prev) => [...prev.filter((i) => i !== "obv"), "obv"]);
          setObvParams({});
          indicatorNames.push("OBV");
          break;
      }
    });

    if (indicatorNames.length > 0) {
      toast.info("Chart synced with Strategy Lab", {
        description: indicatorNames.join(", "),
        duration: 2000,
      });
    }
  }, []);

  const handleAIApplyStrategy = useCallback(
    (config: AIStrategyConfig) => {
      setStrategyIndicators(config.indicators);
      handleSyncAllIndicators({
        indicators: config.indicators,
        clearExisting: true,
      });

      setBacktestResult(config.backtestResult);

      if (config.entryRules) {
        setLongRule(config.entryRules.long);
        setShortRule(config.entryRules.short);
        setTradeLong(config.entryRules.long.conditions.length > 0);
        setTradeShort(config.entryRules.short.conditions.length > 0);
      }

      if (config.exitRules) {
        const derived = deriveExitStateFromAIExitRules(config.exitRules, createEmptyRule);
        setTp(derived.tp);
        setSl(derived.sl);
        setOppositeSignal(derived.oppositeSignal);
        if (derived.maxHoldingCandles !== undefined) {
          setMaxHoldingCandles(derived.maxHoldingCandles);
        }
        setLongExitRule(derived.longExitRule);
        setShortExitRule(derived.shortExitRule);
      }

      setStrategyStep(3);
      setIsLabOpen(true);

      track("ai_strategy_applied", {
        symbol,
        timeframe,
        indicators: config.indicators.map((i) => i.type),
        trades: config.backtestResult.trades?.length ?? 0,
      });

      toast.info("AI strategy applied", {
        description: "Chart and Strategy Lab updated with AI parameters",
        duration: 3000,
      });
    },
    [handleSyncAllIndicators, symbol, timeframe],
  );

  const handleChartIndicatorsChange = useCallback(
    (next: IndicatorType[] | ((prev: IndicatorType[]) => IndicatorType[])) => {
      setActiveIndicators((prev) => {
        const resolved = typeof next === "function" ? next(prev) : next;
        setStrategyIndicators((labPrev) =>
          syncStrategyIndicatorsWithChart(labPrev, resolved, {
            rsiParams,
            macdParams,
            bollingerParams,
            emaParams,
            smaParams,
            atrParams,
            donchianParams,
            williamsParams,
          }),
        );
        return resolved;
      });
    },
    [
      rsiParams,
      macdParams,
      bollingerParams,
      emaParams,
      smaParams,
      atrParams,
      donchianParams,
      williamsParams,
    ],
  );

  const controlBarSharedProps = {
    symbol,
    onSymbolChange: handleSymbolChange,
    timeframe,
    onTimeframeChange: handleTimeframeChange,
    activeIndicators,
    onIndicatorsChange: handleChartIndicatorsChange,
    smaParams,
    onSmaParamsChange: setSmaParams,
    showSRLines,
    onShowSRLinesChange: setShowSRLines,
    sensitivity,
    onSensitivityChange: setSensitivity,
    supportOffset,
    onSupportOffsetChange: setSupportOffset,
    resistanceOffset,
    onResistanceOffsetChange: setResistanceOffset,
    rsiParams,
    onRsiParamsChange: setRsiParams,
    macdParams,
    onMacdParamsChange: setMacdParams,
    bollingerParams,
    onBollingerParamsChange: setBollingerParams,
    emaParams,
    onEmaParamsChange: setEmaParams,
    atrParams,
    onAtrParamsChange: setAtrParams,
    donchianParams,
    onDonchianParamsChange: setDonchianParams,
    williamsParams,
    onWilliamsParamsChange: setWilliamsParams,
    strategyIndicators,
    onStrategyIndicatorsChange: setStrategyIndicators,
    chartType,
    onChartTypeChange: setChartType,
    onOpenStrategyLab: () => setIsLabOpen((prev: boolean) => !prev),
    onSaveSymbol: handleToggleSaveSymbol,
    isSymbolSaved: savedSymbols.some((s) => s.symbol === symbol),
  } as const;

  const strategyLabElement = (
    <StrategyLab
      symbol={symbol}
      timeframe={timeframe}
      sensitivity={sensitivity}
      isOpen={isLabOpen}
      onOpenChange={(open) => {
        if (open) track("strategy_lab_opened");
        setIsLabOpen(open);
      }}
      onRunBacktest={handleRunBacktest}
      onSyncAllIndicators={handleSyncAllIndicators}
      result={backtestResult}
      isLoading={multiBacktestMutation.isPending}
      indicators={strategyIndicators}
      onIndicatorsChange={setStrategyIndicators}
      longRule={longRule}
      onLongRuleChange={setLongRule}
      shortRule={shortRule}
      onShortRuleChange={setShortRule}
      longExitRule={longExitRule}
      onLongExitRuleChange={setLongExitRule}
      shortExitRule={shortExitRule}
      onShortExitRuleChange={setShortExitRule}
      tradeLong={tradeLong}
      onTradeLongChange={setTradeLong}
      tradeShort={tradeShort}
      onTradeShortChange={setTradeShort}
      initialCapital={initialCapital}
      onInitialCapitalChange={setInitialCapital}
      lookbackBarsInput={lookbackBarsInput}
      onLookbackBarsInputChange={setLookbackBarsInput}
      tp={tp}
      onTpChange={setTp}
      sl={sl}
      onSlChange={setSl}
      oppositeSignal={oppositeSignal}
      onOppositeSignalChange={setOppositeSignal}
      maxHoldingCandles={maxHoldingCandles}
      onMaxHoldingCandlesChange={setMaxHoldingCandles}
      currentStep={strategyStep}
      onCurrentStepChange={setStrategyStep}
    />
  );

  const aiChatElement = (
    <AIChat
      isOpen={isAIPanelOpen}
      onOpenChange={setIsAIPanelOpen}
      symbol={symbol}
      timeframe={timeframe}
      onApplyStrategy={handleAIApplyStrategy}
      userProfile={userProfile}
    />
  );

  const chartContent = (
    <>
      {showError ? (
        <div
          className={cn(
            "flex w-full items-center justify-center",
            isCompact ? "min-h-[300px]" : "min-h-[500px]",
          )}
        >
          <div className="flex max-w-sm flex-col items-center gap-4 text-center">
            <div className="rounded-full bg-destructive/10 p-3">
              <AlertTriangle className="h-8 w-8 text-destructive" />
            </div>
            <div className="space-y-1.5">
              <p className="text-sm font-medium text-foreground">Unable to load market data</p>
              <p className="text-xs text-muted-foreground">
                Could not fetch data for <span className="font-mono font-semibold">{symbol}</span>.
                The server may be unavailable or the symbol is not supported.
              </p>
            </div>
            <Button variant="outline" size="sm" onClick={handleRetryFetch} className="gap-2">
              <RefreshCw className="h-3.5 w-3.5" />
              Retry
            </Button>
          </div>
        </div>
      ) : (
        <TradingChart
          data={candles}
          isLoading={showLoading}
          chartType={chartType}
          compact={isCompact}
          trades={backtestResult?.trades}
          swingLevels={showSRLines ? swingLevels : []}
          activeIndicators={activeIndicators}
          indicatorData={indicatorData}
          supportOffset={supportOffset}
          resistanceOffset={resistanceOffset}
          symbol={symbol}
          assetClass={assetClass}
          rsiParams={rsiParams}
          macdParams={macdParams}
          bollingerParams={bollingerParams}
          onLoadMoreData={loadMoreData}
          isLoadingMore={isLoadingMore}
          hasReachedEnd={hasReachedEnd}
          emaParams={emaParams}
          donchianParams={donchianParams}
          williamsParams={williamsParams}
          obvParams={obvParams}
          atrParams={atrParams}
          initialVisibleRange={chartVisibleRange ?? undefined}
          onVisibleRangeChange={setChartVisibleRange}
        />
      )}
    </>
  );

  const mobileChartContent = (
    <>
      {showError ? (
        <div className="flex min-h-[200px] w-full items-center justify-center">
          <div className="flex max-w-sm flex-col items-center gap-4 text-center">
            <div className="rounded-full bg-destructive/10 p-3">
              <AlertTriangle className="h-8 w-8 text-destructive" />
            </div>
            <div className="space-y-1.5">
              <p className="text-sm font-medium text-foreground">Unable to load market data</p>
              <p className="text-xs text-muted-foreground">
                Could not fetch data for <span className="font-mono font-semibold">{symbol}</span>.
              </p>
            </div>
            <Button variant="outline" size="sm" onClick={handleRetryFetch} className="gap-2">
              <RefreshCw className="h-3.5 w-3.5" />
              Retry
            </Button>
          </div>
        </div>
      ) : (
        <MobileLineChart
          data={candles}
          isLoading={showLoading}
          symbol={symbol}
          assetClass={assetClass}
        />
      )}
    </>
  );

  const symbolPanelContent = (
    <div className="flex flex-1 flex-col gap-2 overflow-y-auto p-2">
      <Button
        variant="outline"
        size="sm"
        className="w-full gap-1.5 text-xs"
        onClick={handleAddCurrentSymbol}
        disabled={savedSymbols.some((s) => s.symbol === symbol)}
      >
        <Plus className="h-3.5 w-3.5" />
        Save current symbol
      </Button>

      <p className="pt-1 text-xs font-medium text-muted-foreground">Top stocks (S&P 500)</p>
      {SYMBOL_LIST.map((item) => (
        <div
          key={item.symbol}
          className={cn(
            "group flex items-center gap-1 rounded-md",
            symbol === item.symbol && "bg-primary/15",
          )}
        >
          <button
            type="button"
            onClick={() => handleSymbolChange(item.symbol)}
            className={cn(
              "min-w-0 flex-1 rounded-md px-2 py-2 text-left transition-colors hover:bg-secondary/60 focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-1",
              symbol === item.symbol && "text-primary",
            )}
          >
            <div className="truncate font-mono text-xs font-semibold text-foreground">
              {item.symbol}
            </div>
            <div className="mt-0.5 truncate text-[10px] text-muted-foreground">
              {item.name ?? item.symbol}
            </div>
          </button>
        </div>
      ))}

      {savedSymbols.length > 0 && (
        <>
          <p className="mt-1 border-t border-border/50 pt-2 text-xs font-medium text-muted-foreground">
            Saved symbols
          </p>
          {savedSymbols.map((item) => (
            <div
              key={item.symbol}
              className={cn(
                "group flex items-center gap-1 rounded-md",
                symbol === item.symbol && "bg-primary/15",
              )}
            >
              <button
                type="button"
                onClick={() => handleSymbolChange(item.symbol)}
                className={cn(
                  "min-w-0 flex-1 rounded-md px-2 py-2 text-left transition-colors hover:bg-secondary/60 focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-1",
                  symbol === item.symbol && "text-primary",
                )}
              >
                <div className="truncate font-mono text-xs font-semibold text-foreground">
                  {item.symbol}
                </div>
                <div className="mt-0.5 truncate text-[10px] text-muted-foreground">
                  {item.name ?? item.symbol}
                </div>
              </button>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  handleRemoveSymbol(item.symbol);
                }}
                className="shrink-0 rounded p-1.5 text-muted-foreground hover:bg-destructive/10 hover:text-destructive focus:outline-none focus:ring-2 focus:ring-ring"
                aria-label={`Remove ${item.symbol} from list`}
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </>
      )}
    </div>
  );

  if (isCompact) {
    return (
      <div className={cn("flex h-screen w-screen flex-col overflow-hidden bg-background")}>
        <ChartLoadingOverlay
          isLoading={isChartTransitioning}
          message={loadingMessage}
          subMessage="Please wait while we fetch the latest data"
        />
        <MobileLayout
          symbol={symbol}
          timeframe={timeframe}
          onTimeframeChange={handleTimeframeChange}
          candles={candles}
          assetClass={assetClass}
          isLabOpen={isLabOpen}
          onLabOpenChange={(open) => {
            if (open) track("strategy_lab_opened");
            setIsLabOpen(open);
          }}
          isAIPanelOpen={isAIPanelOpen}
          onAIPanelOpenChange={setIsAIPanelOpen}
          isSymbolPanelOpen={isSymbolPanelOpen}
          onSymbolPanelOpenChange={setIsSymbolPanelOpen}
          onLogout={handleLogout}
          controlBarProps={controlBarSharedProps}
          chartContent={chartContent}
          mobileChartContent={mobileChartContent}
          aiChatElement={aiChatElement}
          strategyLabElement={strategyLabElement}
          symbolPanelContent={symbolPanelContent}
        />
        <OnboardingModal
          open={isOnboardingOpen}
          onOpenChange={setIsOnboardingOpen}
          onComplete={handleOnboardingComplete}
          onSkip={handleOnboardingSkip}
        />
      </div>
    );
  }

  return (
    <div className={cn("flex h-screen w-screen flex-col overflow-hidden bg-background")}>
      <ChartLoadingOverlay
        isLoading={isChartTransitioning}
        message={loadingMessage}
        subMessage="Please wait while we fetch the latest data"
      />

      {/* ── Desktop Header ─────────────────────────────────────────── */}
      <header className="flex flex-shrink-0 items-center gap-2 border-b border-border/50 p-2">
        <div className="border-r border-border/50 pr-3">
          <AtraLogo iconSize={22} textSize="text-sm" />
        </div>

        <div className="border-r border-border/50 pr-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setIsSymbolPanelOpen((prev) => !prev)}
            className="h-7 gap-1.5 px-2 text-xs"
          >
            <LayoutList className="h-3.5 w-3.5 text-primary" />
            <span>Symbol</span>
          </Button>
        </div>

        <ControlBar {...controlBarSharedProps} layout="horizontal" />

        <div className="border-l border-border/50 pl-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setIsAIPanelOpen((prev) => !prev)}
            className="h-7 gap-1.5 px-2 text-xs"
          >
            <Sparkles className="h-3.5 w-3.5 text-primary" />
            <span>AI</span>
          </Button>
        </div>

        <div className="border-l border-border/50 pl-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setIsFullAnalysisPanelOpen((prev) => !prev);
            }}
            className="h-7 gap-1.5 px-2 text-xs"
          >
            <FileText className="h-3.5 w-3.5 text-primary" />
            <span>Full Analysis</span>
          </Button>
        </div>

        <div className="ml-auto flex items-center gap-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setIsOnboardingOpen(true)}
            className="h-7 gap-1.5 px-2 text-xs text-muted-foreground hover:text-foreground"
            title="Edit trading profile"
          >
            <User className="h-3.5 w-3.5" />
            <span>Profile</span>
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={handleLogout}
            className="h-7 gap-1.5 px-2 text-xs text-muted-foreground hover:text-foreground"
          >
            <LogOut className="h-3.5 w-3.5" />
            <span>Log out</span>
          </Button>
        </div>
      </header>

      {/* ── Desktop Main content ─────────────────────────────────── */}
      <div className="flex min-h-0 flex-1">
        {/* Full Analysis panel — inline column */}
        <div
          className={cn(
            "h-full flex-shrink-0 overflow-hidden transition-[width] duration-200 ease-in-out",
            isFullAnalysisPanelOpen ? "w-80" : "w-0",
          )}
        >
          <FullAnalysisPanel
            isOpen={isFullAnalysisPanelOpen}
            onOpenChange={setIsFullAnalysisPanelOpen}
            onRunAnalysis={() =>
              fullAnalysisMutation.mutate({
                symbol,
                timeframe,
                user_profile: userProfile ?? undefined,
              })
            }
            result={fullAnalysisMutation.data ?? null}
            isLoading={fullAnalysisMutation.isPending}
            error={fullAnalysisMutation.error}
            symbol={symbol}
            timeframe={timeframe}
          />
        </div>

        {/* AI panel — inline column */}
        <div
          className={cn(
            "h-full flex-shrink-0 overflow-hidden transition-[width] duration-200 ease-in-out",
            isAIPanelOpen ? "w-80" : "w-0",
          )}
        >
          {aiChatElement}
        </div>

        {/* Center column: Chart + Status Bar */}
        <div className="flex min-w-[400px] flex-1 flex-col">
          <div className="flex min-h-0 flex-1 flex-col p-2 pb-0">
            <div className="glass-panel flex min-h-0 flex-1 flex-col overflow-y-auto rounded-b-none rounded-t-lg border-b-0">
              {chartContent}
            </div>
          </div>

          {/* Status Bar */}
          <footer className="flex h-6 flex-shrink-0 items-center justify-between border-t border-border/50 bg-card/50 px-4">
            <div className="flex items-center gap-4 font-mono text-[10px] text-muted-foreground">
              {activeIndicators.length > 0 && (
                <span>Indicators: {activeIndicators.join(", ").toUpperCase()}</span>
              )}
            </div>
          </footer>
        </div>

        {/* Strategy Lab — inline column */}
        <div
          className={cn(
            "h-full flex-shrink-0 overflow-hidden transition-[width] duration-200 ease-in-out",
            isLabOpen ? "w-[36rem]" : "w-0",
          )}
        >
          {strategyLabElement}
        </div>
      </div>

      {/* Symbol Panel (left-side sheet) */}
      <Sheet open={isSymbolPanelOpen} onOpenChange={setIsSymbolPanelOpen} modal={false}>
        <SheetContent
          side="left"
          className="flex w-44 max-w-[11rem] flex-col border-r border-border/50 bg-background p-0"
          overlayClassName="pointer-events-none"
          onInteractOutside={(e) => e.preventDefault()}
        >
          <SheetHeader className="shrink-0 items-center gap-2 border-b border-border/50 px-3 py-2.5 pr-10 text-left">
            <SheetTitle className="text-sm font-medium">Symbols</SheetTitle>
          </SheetHeader>
          {symbolPanelContent}
        </SheetContent>
      </Sheet>

      <OnboardingModal
        open={isOnboardingOpen}
        onOpenChange={setIsOnboardingOpen}
        onComplete={handleOnboardingComplete}
        onSkip={handleOnboardingSkip}
      />
    </div>
  );
};

export default Index;
