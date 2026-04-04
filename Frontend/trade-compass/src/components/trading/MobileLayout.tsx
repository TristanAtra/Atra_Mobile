import { useCallback, useMemo, useRef, useState, useEffect } from "react";
import {
  LayoutList,
  LogOut,
  Menu,
  TrendingUp,
  TrendingDown,
  Maximize2,
  Minimize2,
} from "lucide-react";
import { ControlBar } from "@/components/trading/ControlBar";
import { TimeframePills } from "@/components/trading/TimeframePills";
import { MobileBottomPanel } from "@/components/trading/MobileBottomPanel";
import { Button } from "@/components/ui/button";
import { AtraLogo } from "@/components/AtraLogo";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { cn, getPriceDecimals } from "@/lib/utils";

import type { ReactNode } from "react";
import type { Candle, AssetClass } from "@/types/trading";

type PanelTab = "ai" | "lab";

interface MobileLayoutProps {
  symbol: string;
  timeframe: string;
  onTimeframeChange: (tf: string) => void;
  candles: Candle[];
  assetClass: AssetClass;
  isLabOpen: boolean;
  onLabOpenChange: (open: boolean) => void;
  isAIPanelOpen: boolean;
  onAIPanelOpenChange: (open: boolean) => void;
  isSymbolPanelOpen: boolean;
  onSymbolPanelOpenChange: (open: boolean) => void;
  onLogout: () => void;
  controlBarProps: Record<string, unknown>;
  chartContent: ReactNode;
  aiChatElement: ReactNode;
  strategyLabElement: ReactNode;
  symbolPanelContent: ReactNode;
  /** Simplified line chart for portrait mode (pass a line-chart-only version) */
  mobileChartContent?: ReactNode;
}

export function MobileLayout({
  symbol,
  timeframe,
  onTimeframeChange,
  candles,
  assetClass,
  isLabOpen,
  onLabOpenChange,
  isAIPanelOpen,
  onAIPanelOpenChange,
  isSymbolPanelOpen,
  onSymbolPanelOpenChange,
  onLogout,
  controlBarProps,
  chartContent,
  aiChatElement,
  strategyLabElement,
  symbolPanelContent,
  mobileChartContent,
}: MobileLayoutProps) {
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const [isFullScreen, setIsFullScreen] = useState(false);
  const [isPanelExpanded, setIsPanelExpanded] = useState(false);

  // Keep a ref so the fullscreenchange listener always sees fresh state
  // without needing to be re-registered on every render.
  const isFullScreenRef = useRef(isFullScreen);
  isFullScreenRef.current = isFullScreen;

  const activeTab: PanelTab | null = isAIPanelOpen ? "ai" : isLabOpen ? "lab" : null;

  const handleTabChange = useCallback(
    (tab: PanelTab | null) => {
      onAIPanelOpenChange(tab === "ai");
      onLabOpenChange(tab === "lab");
    },
    [onAIPanelOpenChange, onLabOpenChange],
  );

  const handleEnterFullScreen = useCallback(async () => {
    onAIPanelOpenChange(false);
    onLabOpenChange(false);
    setIsPanelExpanded(false);
    setIsFullScreen(true);
    try {
      // Native fullscreen is required before orientation lock will be granted.
      await document.documentElement.requestFullscreen();
      if (screen.orientation && "lock" in screen.orientation) {
        await (screen.orientation as ScreenOrientation).lock("landscape");
      }
    } catch {
      // Browser fullscreen or orientation lock not supported — in-app view still works.
    }
  }, [onAIPanelOpenChange, onLabOpenChange]);

  const handleExitFullScreen = useCallback(async () => {
    setIsFullScreen(false);
    try {
      if (document.fullscreenElement) {
        await document.exitFullscreen();
      }
    } catch {
      // Ignore failures (e.g. already exited)
    }
  }, []);

  const handleToggleFullScreen = useCallback(() => {
    if (isFullScreenRef.current) {
      void handleExitFullScreen();
    } else {
      void handleEnterFullScreen();
    }
  }, [handleEnterFullScreen, handleExitFullScreen]);

  // Sync React state when the browser exits fullscreen externally
  // (e.g. Escape key on desktop, Android back button).
  useEffect(() => {
    const onFullscreenChange = () => {
      if (!document.fullscreenElement && isFullScreenRef.current) {
        setIsFullScreen(false);
      }
    };
    document.addEventListener("fullscreenchange", onFullscreenChange);
    return () => document.removeEventListener("fullscreenchange", onFullscreenChange);
  }, []);

  // Close expanded panel when tab is closed
  useEffect(() => {
    if (activeTab === null) {
      setIsPanelExpanded(false);
    }
  }, [activeTab]);

  const priceInfo = useMemo(() => {
    if (candles.length === 0) return null;
    const latest = candles[candles.length - 1];
    const previous = candles.length > 1 ? candles[candles.length - 2] : latest;
    const change = latest.close - previous.close;
    const changePercent = (change / previous.close) * 100;
    const decimals = getPriceDecimals(candles, latest.close, assetClass);
    return {
      price: latest.close,
      change,
      changePercent,
      isPositive: change >= 0,
      decimals,
    };
  }, [candles, assetClass]);

  if (isFullScreen) {
    return (
      <>
        {/* Full-screen landscape: full chart fills entire viewport */}
        <div className="relative flex min-h-0 flex-1 flex-col">
          <div className="flex min-h-0 flex-1 flex-col">{chartContent}</div>

          {/* Floating exit button */}
          <button
            type="button"
            onClick={handleToggleFullScreen}
            className="absolute right-3 top-3 z-30 flex h-9 w-9 items-center justify-center rounded-full bg-card/80 shadow-md backdrop-blur-sm transition-colors hover:bg-card"
          >
            <Minimize2 className="h-4 w-4 text-foreground" />
          </button>
        </div>
      </>
    );
  }

  return (
    <>
      {/* ── Mobile Header ─────────────────────────────────────── */}
      <header className="flex flex-shrink-0 items-center gap-1.5 border-b border-border/50 px-2 py-1.5">
        <div className="pr-1">
          <AtraLogo iconSize={24} textSize="text-xs" />
        </div>

        <Button
          variant="ghost"
          size="sm"
          onClick={() => onSymbolPanelOpenChange(!isSymbolPanelOpen)}
          className="h-7 gap-1 px-1 text-xs"
        >
          <LayoutList className="h-3.5 w-3.5 text-primary" />
        </Button>

        <div className="flex min-w-0 items-baseline gap-1.5">
          <span className="font-mono text-xs font-semibold">{symbol}</span>
          <span className="text-[10px] text-muted-foreground">{timeframe.toUpperCase()}</span>

          {priceInfo && (
            <>
              <span className="font-mono text-xs font-medium">
                {priceInfo.price.toLocaleString(undefined, {
                  minimumFractionDigits: priceInfo.decimals,
                  maximumFractionDigits: priceInfo.decimals,
                })}
              </span>
              <span
                className={cn(
                  "inline-flex items-center gap-0.5 font-mono text-[10px] font-medium",
                  priceInfo.isPositive
                    ? "text-[hsl(var(--bullish))]"
                    : "text-[hsl(var(--bearish))]",
                )}
              >
                {priceInfo.isPositive ? (
                  <TrendingUp className="h-2.5 w-2.5" />
                ) : (
                  <TrendingDown className="h-2.5 w-2.5" />
                )}
                {priceInfo.isPositive ? "+" : ""}
                {priceInfo.changePercent.toFixed(2)}%
              </span>
            </>
          )}
        </div>

        <div className="ml-auto flex shrink-0 items-center gap-0.5">
          <Button
            variant="ghost"
            size="sm"
            onClick={handleToggleFullScreen}
            className="h-8 w-8 p-0"
            aria-label="Full-screen chart"
          >
            <Maximize2 className="h-3.5 w-3.5" />
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setIsMobileMenuOpen((prev) => !prev)}
            className="h-8 w-8 p-0"
          >
            <Menu className="h-4 w-4" />
          </Button>
        </div>
      </header>

      {/* ── Mobile menu sheet (controls + logout) ── */}
      <Sheet open={isMobileMenuOpen} onOpenChange={setIsMobileMenuOpen}>
        <SheetContent side="right" className="flex w-80 flex-col p-0 sm:max-w-sm" hideClose>
          <SheetHeader className="shrink-0 border-b border-border/50 px-4 py-3">
            <SheetTitle className="text-sm font-medium">Menu</SheetTitle>
          </SheetHeader>
          <div className="flex-1 overflow-y-auto px-4 py-3">
            <ControlBar {...(controlBarProps as any)} layout="vertical" />
          </div>
          <div className="shrink-0 border-t border-border/50 p-3">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setIsMobileMenuOpen(false);
                onLogout();
              }}
              className="h-10 w-full justify-start gap-2 px-3 text-xs text-muted-foreground hover:text-foreground"
            >
              <LogOut className="h-4 w-4" />
              Log out
            </Button>
          </div>
        </SheetContent>
      </Sheet>

      {/* ── Timeframe pills ── */}
      <TimeframePills timeframe={timeframe} onTimeframeChange={onTimeframeChange} />

      {/* ── Main content: simplified chart fills remaining space, panel below ── */}
      {!isPanelExpanded && (
        <div className="flex min-h-0 flex-1 flex-col">
          <div
            className="relative flex min-h-0 flex-1 flex-col p-1 pb-0"
            onClick={handleToggleFullScreen}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") handleToggleFullScreen();
            }}
          >
            <div className="glass-panel flex min-h-0 flex-1 flex-col overflow-hidden rounded-b-none rounded-t-lg border-b-0">
              {mobileChartContent ?? chartContent}
            </div>
            {/* Tap-to-expand hint */}
            <div className="pointer-events-none absolute bottom-1 left-1/2 z-10 -translate-x-1/2">
              <div className="flex items-center gap-1 rounded-full bg-card/70 px-2.5 py-1 text-[9px] text-muted-foreground backdrop-blur-sm">
                <Maximize2 className="h-2.5 w-2.5" />
                Tap for full chart
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ── Bottom panel: AI Chat / Strategy Lab tabs ── */}
      <MobileBottomPanel
        activeTab={activeTab}
        onTabChange={handleTabChange}
        aiChatElement={aiChatElement}
        strategyLabElement={strategyLabElement}
        isExpanded={isPanelExpanded}
        onExpandedChange={setIsPanelExpanded}
      />

      <Sheet open={isSymbolPanelOpen} onOpenChange={onSymbolPanelOpenChange} modal>
        <SheetContent
          side="left"
          className="flex w-64 flex-col border-r border-border/50 bg-background p-0 sm:max-w-xs"
        >
          <SheetHeader className="shrink-0 items-center gap-2 border-b border-border/50 px-3 py-2.5 pr-10 text-left">
            <SheetTitle className="text-sm font-medium">Watchlist</SheetTitle>
          </SheetHeader>
          {symbolPanelContent}
        </SheetContent>
      </Sheet>
    </>
  );
}
