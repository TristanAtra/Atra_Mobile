import { AlertTriangle, RefreshCw } from "lucide-react";
import { track } from "@/lib/analytics";
import { TradingChart } from "@/components/trading/TradingChart";
import { StrategyLab } from "@/components/trading/StrategyLab";
import { AIChat } from "@/components/trading/AIChat";
import { ChartLoadingOverlay } from "@/components/ui/chart-loading-overlay";
import { Button } from "@/components/ui/button";
import { useDeviceClass } from "@/hooks/use-mobile";
import { MobileLayout } from "@/components/trading/MobileLayout";
import { MobileLineChart } from "@/components/trading/MobileLineChart";
import { OnboardingModal } from "@/components/trading/OnboardingModal";
import { SymbolPanel } from "@/components/trading/SymbolPanel";
import { DesktopDashboard } from "@/components/trading/DesktopDashboard";
import { useDashboardState } from "@/hooks/useDashboardState";
import { cn } from "@/lib/utils";

const Index = () => {
  const device = useDeviceClass();
  const isCompact = device === "mobile" || device === "tablet";
  const state = useDashboardState();

  const controlBarSharedProps = {
    symbol: state.symbol,
    onSymbolChange: state.handleSymbolChange,
    timeframe: state.timeframe,
    onTimeframeChange: state.handleTimeframeChange,
    activeIndicators: state.activeIndicators,
    onIndicatorsChange: state.handleChartIndicatorsChange,
    smaParams: state.smaParams,
    onSmaParamsChange: state.setSmaParams,
    showSRLines: state.showSRLines,
    onShowSRLinesChange: state.setShowSRLines,
    sensitivity: state.sensitivity,
    onSensitivityChange: state.setSensitivity,
    supportOffset: state.supportOffset,
    onSupportOffsetChange: state.setSupportOffset,
    resistanceOffset: state.resistanceOffset,
    onResistanceOffsetChange: state.setResistanceOffset,
    rsiParams: state.rsiParams,
    onRsiParamsChange: state.setRsiParams,
    macdParams: state.macdParams,
    onMacdParamsChange: state.setMacdParams,
    bollingerParams: state.bollingerParams,
    onBollingerParamsChange: state.setBollingerParams,
    emaParams: state.emaParams,
    onEmaParamsChange: state.setEmaParams,
    atrParams: state.atrParams,
    onAtrParamsChange: state.setAtrParams,
    donchianParams: state.donchianParams,
    onDonchianParamsChange: state.setDonchianParams,
    williamsParams: state.williamsParams,
    onWilliamsParamsChange: state.setWilliamsParams,
    strategyIndicators: state.strategyIndicators,
    onStrategyIndicatorsChange: state.setStrategyIndicators,
    chartType: state.chartType,
    onChartTypeChange: state.setChartType,
    onOpenStrategyLab: () => state.setIsLabOpen((prev: boolean) => !prev),
    onSaveSymbol: state.handleToggleSaveSymbol,
    isSymbolSaved: state.savedSymbols.some((s) => s.symbol === state.symbol),
  } as const;

  const strategyLabElement = (
    <StrategyLab
      symbol={state.symbol}
      timeframe={state.timeframe}
      sensitivity={state.sensitivity}
      isOpen={state.isLabOpen}
      onOpenChange={(open) => {
        if (open) track("strategy_lab_opened");
        state.setIsLabOpen(open);
      }}
      onRunBacktest={state.handleRunBacktest}
      onSyncAllIndicators={state.handleSyncAllIndicators}
      result={state.backtestResult}
      isLoading={state.multiBacktestMutation.isPending}
      indicators={state.strategyIndicators}
      onIndicatorsChange={state.setStrategyIndicators}
      longRule={state.longRule}
      onLongRuleChange={state.setLongRule}
      shortRule={state.shortRule}
      onShortRuleChange={state.setShortRule}
      longExitRule={state.longExitRule}
      onLongExitRuleChange={state.setLongExitRule}
      shortExitRule={state.shortExitRule}
      onShortExitRuleChange={state.setShortExitRule}
      tradeLong={state.tradeLong}
      onTradeLongChange={state.setTradeLong}
      tradeShort={state.tradeShort}
      onTradeShortChange={state.setTradeShort}
      initialCapital={state.initialCapital}
      onInitialCapitalChange={state.setInitialCapital}
      lookbackBarsInput={state.lookbackBarsInput}
      onLookbackBarsInputChange={state.setLookbackBarsInput}
      tp={state.tp}
      onTpChange={state.setTp}
      sl={state.sl}
      onSlChange={state.setSl}
      oppositeSignal={state.oppositeSignal}
      onOppositeSignalChange={state.setOppositeSignal}
      maxHoldingCandles={state.maxHoldingCandles}
      onMaxHoldingCandlesChange={state.setMaxHoldingCandles}
      currentStep={state.strategyStep}
      onCurrentStepChange={state.setStrategyStep}
    />
  );

  const aiChatElement = (
    <AIChat
      isOpen={state.isAIPanelOpen}
      onOpenChange={state.setIsAIPanelOpen}
      symbol={state.symbol}
      timeframe={state.timeframe}
      onApplyStrategy={state.handleAIApplyStrategy}
      userProfile={state.userProfile}
      onRunFullAnalysis={(modelMode) =>
        state.fullAnalysisMutation.mutate({
          symbol: state.symbol,
          timeframe: state.timeframe,
          user_profile: state.userProfile ?? undefined,
          model_mode: modelMode,
        })
      }
      fullAnalysisResult={state.fullAnalysisMutation.data ?? null}
      isFullAnalysisLoading={state.fullAnalysisMutation.isPending}
    />
  );

  const chartContent = (
    <>
      {state.showError ? (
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
                Could not fetch data for{" "}
                <span className="font-mono font-semibold">{state.symbol}</span>. The server may be
                unavailable or the symbol is not supported.
              </p>
            </div>
            <Button variant="outline" size="sm" onClick={state.handleRetryFetch} className="gap-2">
              <RefreshCw className="h-3.5 w-3.5" />
              Retry
            </Button>
          </div>
        </div>
      ) : (
        <TradingChart
          data={state.candles}
          isLoading={state.showLoading}
          chartType={state.chartType}
          compact={isCompact}
          trades={state.backtestResult?.trades}
          swingLevels={state.showSRLines ? state.swingLevels : []}
          activeIndicators={state.activeIndicators}
          indicatorData={state.indicatorData}
          supportOffset={state.supportOffset}
          resistanceOffset={state.resistanceOffset}
          symbol={state.symbol}
          assetClass={state.assetClass}
          rsiParams={state.rsiParams}
          macdParams={state.macdParams}
          bollingerParams={state.bollingerParams}
          onLoadMoreData={state.loadMoreData}
          isLoadingMore={state.isLoadingMore}
          hasReachedEnd={state.hasReachedEnd}
          emaParams={state.emaParams}
          donchianParams={state.donchianParams}
          williamsParams={state.williamsParams}
          obvParams={state.obvParams}
          atrParams={state.atrParams}
          initialVisibleRange={state.chartVisibleRange ?? undefined}
          onVisibleRangeChange={state.setChartVisibleRange}
        />
      )}
    </>
  );

  const mobileChartContent = (
    <>
      {state.showError ? (
        <div className="flex min-h-[200px] w-full items-center justify-center">
          <div className="flex max-w-sm flex-col items-center gap-4 text-center">
            <div className="rounded-full bg-destructive/10 p-3">
              <AlertTriangle className="h-8 w-8 text-destructive" />
            </div>
            <div className="space-y-1.5">
              <p className="text-sm font-medium text-foreground">Unable to load market data</p>
              <p className="text-xs text-muted-foreground">
                Could not fetch data for{" "}
                <span className="font-mono font-semibold">{state.symbol}</span>.
              </p>
            </div>
            <Button variant="outline" size="sm" onClick={state.handleRetryFetch} className="gap-2">
              <RefreshCw className="h-3.5 w-3.5" />
              Retry
            </Button>
          </div>
        </div>
      ) : (
        <MobileLineChart
          data={state.candles}
          isLoading={state.showLoading}
          symbol={state.symbol}
          assetClass={state.assetClass}
        />
      )}
    </>
  );

  const symbolPanelContent = (
    <SymbolPanel
      symbol={state.symbol}
      savedSymbols={state.savedSymbols}
      onSymbolChange={state.handleSymbolChange}
      onAddCurrentSymbol={state.handleAddCurrentSymbol}
      onRemoveSymbol={state.handleRemoveSymbol}
    />
  );

  if (isCompact) {
    return (
      <div className={cn("flex h-screen w-screen flex-col overflow-hidden bg-background")}>
        <ChartLoadingOverlay
          isLoading={state.isChartTransitioning}
          message={state.loadingMessage}
          subMessage="Please wait while we fetch the latest data"
        />
        <MobileLayout
          symbol={state.symbol}
          timeframe={state.timeframe}
          onTimeframeChange={state.handleTimeframeChange}
          candles={state.candles}
          assetClass={state.assetClass}
          isLabOpen={state.isLabOpen}
          onLabOpenChange={(open) => {
            if (open) track("strategy_lab_opened");
            state.setIsLabOpen(open);
          }}
          isAIPanelOpen={state.isAIPanelOpen}
          onAIPanelOpenChange={state.setIsAIPanelOpen}
          isSymbolPanelOpen={state.isSymbolPanelOpen}
          onSymbolPanelOpenChange={state.setIsSymbolPanelOpen}
          onLogout={state.handleLogout}
          controlBarProps={controlBarSharedProps}
          chartContent={chartContent}
          mobileChartContent={mobileChartContent}
          aiChatElement={aiChatElement}
          strategyLabElement={strategyLabElement}
          symbolPanelContent={symbolPanelContent}
        />
        <OnboardingModal
          open={state.isOnboardingOpen}
          onOpenChange={state.setIsOnboardingOpen}
          onComplete={state.handleOnboardingComplete}
          onSkip={state.handleOnboardingSkip}
        />
      </div>
    );
  }

  return (
    <DesktopDashboard
      isChartTransitioning={state.isChartTransitioning}
      loadingMessage={state.loadingMessage}
      isSymbolPanelOpen={state.isSymbolPanelOpen}
      onSymbolPanelOpenChange={state.setIsSymbolPanelOpen}
      isAIPanelOpen={state.isAIPanelOpen}
      onAIPanelOpenChange={state.setIsAIPanelOpen}
      isLabOpen={state.isLabOpen}
      activeIndicators={state.activeIndicators}
      controlBarProps={controlBarSharedProps}
      chartContent={chartContent}
      aiChatElement={aiChatElement}
      strategyLabElement={strategyLabElement}
      symbolPanelContent={symbolPanelContent}
      isOnboardingOpen={state.isOnboardingOpen}
      onOnboardingOpenChange={state.setIsOnboardingOpen}
      onOnboardingComplete={state.handleOnboardingComplete}
      onOnboardingSkip={state.handleOnboardingSkip}
      onLogout={state.handleLogout}
    />
  );
};

export default Index;
