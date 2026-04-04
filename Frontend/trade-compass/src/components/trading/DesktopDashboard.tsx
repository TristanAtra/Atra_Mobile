import { LayoutList, LogOut, Sparkles, User, X } from "lucide-react";
import { AtraLogo } from "@/components/AtraLogo";
import { ControlBar } from "@/components/trading/ControlBar";
import { Button } from "@/components/ui/button";
import { ChartLoadingOverlay } from "@/components/ui/chart-loading-overlay";
import { OnboardingModal } from "@/components/trading/OnboardingModal";
import { cn } from "@/lib/utils";
import type { IndicatorType } from "@/types/trading";
import type { UserProfile } from "@/types/userProfile";
import type { ComponentProps } from "react";

type ControlBarProps = ComponentProps<typeof ControlBar>;

interface DesktopDashboardProps {
  /** Whether the chart loading overlay should be shown */
  isChartTransitioning: boolean;
  loadingMessage: string;
  /** Symbol panel sheet open state */
  isSymbolPanelOpen: boolean;
  onSymbolPanelOpenChange: (open: boolean) => void;
  /** AI panel open state */
  isAIPanelOpen: boolean;
  onAIPanelOpenChange: (open: boolean) => void;
  /** Strategy Lab open state */
  isLabOpen: boolean;
  /** Active chart indicators for status bar */
  activeIndicators: IndicatorType[];
  /** Shared props forwarded to ControlBar */
  controlBarProps: ControlBarProps;
  /** Pre-built chart JSX element */
  chartContent: React.ReactNode;
  /** Pre-built AI chat JSX element */
  aiChatElement: React.ReactNode;
  /** Pre-built strategy lab JSX element */
  strategyLabElement: React.ReactNode;
  /** Pre-built symbol panel content JSX element */
  symbolPanelContent: React.ReactNode;
  /** Onboarding modal state */
  isOnboardingOpen: boolean;
  onOnboardingOpenChange: (open: boolean) => void;
  onOnboardingComplete: (profile: UserProfile) => Promise<void>;
  onOnboardingSkip: (profile: UserProfile) => Promise<void>;
  /** Logout handler */
  onLogout: () => void;
}

export function DesktopDashboard({
  isChartTransitioning,
  loadingMessage,
  isSymbolPanelOpen,
  onSymbolPanelOpenChange,
  isAIPanelOpen,
  onAIPanelOpenChange,
  isLabOpen,
  activeIndicators,
  controlBarProps,
  chartContent,
  aiChatElement,
  strategyLabElement,
  symbolPanelContent,
  isOnboardingOpen,
  onOnboardingOpenChange,
  onOnboardingComplete,
  onOnboardingSkip,
  onLogout,
}: DesktopDashboardProps) {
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
          <AtraLogo iconSize={28} textSize="text-sm" />
        </div>

        <div className="border-r border-border/50 pr-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => onSymbolPanelOpenChange(!isSymbolPanelOpen)}
            className="h-7 gap-1.5 px-2 text-xs"
          >
            <LayoutList className="h-3.5 w-3.5 text-primary" />
            <span>Watchlist</span>
          </Button>
        </div>

        <ControlBar {...controlBarProps} layout="horizontal" />

        <div className="border-l border-border/50 pl-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => onAIPanelOpenChange(!isAIPanelOpen)}
            className="h-7 gap-1.5 px-2 text-xs"
          >
            <Sparkles className="h-3.5 w-3.5 text-primary" />
            <span>Analyst</span>
          </Button>
        </div>

        <div className="ml-auto flex items-center gap-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => onOnboardingOpenChange(true)}
            className="h-7 gap-1.5 px-2 text-xs text-muted-foreground hover:text-foreground"
            title="Edit trading profile"
          >
            <User className="h-3.5 w-3.5" />
            <span>Profile</span>
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={onLogout}
            className="h-7 gap-1.5 px-2 text-xs text-muted-foreground hover:text-foreground"
          >
            <LogOut className="h-3.5 w-3.5" />
            <span>Log out</span>
          </Button>
        </div>
      </header>

      {/* ── Desktop Main content ─────────────────────────────────── */}
      <div className="flex min-h-0 flex-1">
        {/* Watchlist — inline column */}
        <div
          className={cn(
            "h-full flex-shrink-0 overflow-hidden transition-[width] duration-200 ease-in-out",
            isSymbolPanelOpen ? "w-44" : "w-0",
          )}
        >
          <div className="flex h-full w-44 flex-col border-r border-border/50 bg-background">
            <div className="flex shrink-0 items-center justify-between border-b border-border/50 px-3 py-2.5">
              <span className="text-sm font-medium">Watchlist</span>
              <Button
                variant="ghost"
                size="sm"
                className="h-5 w-5 p-0 text-muted-foreground hover:text-foreground"
                onClick={() => onSymbolPanelOpenChange(false)}
              >
                <X className="h-3.5 w-3.5" />
              </Button>
            </div>
            {symbolPanelContent}
          </div>
        </div>

        {/* AI panel — inline column */}
        <div
          className={cn(
            "h-full flex-shrink-0 overflow-hidden transition-[width] duration-200 ease-in-out",
            isAIPanelOpen ? "w-[36rem]" : "w-0",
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
            isLabOpen ? "w-[28rem]" : "w-0",
          )}
        >
          {strategyLabElement}
        </div>
      </div>

      <OnboardingModal
        open={isOnboardingOpen}
        onOpenChange={onOnboardingOpenChange}
        onComplete={onOnboardingComplete}
        onSkip={onOnboardingSkip}
      />
    </div>
  );
}
