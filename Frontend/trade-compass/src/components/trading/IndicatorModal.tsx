import React, { useState, useMemo } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Search, Star, TrendingUp, Activity, Layers, GitBranch, X, LayoutGrid } from "lucide-react";
import { useIsMobile } from "@/hooks/use-mobile";
import { IndicatorSettingsPopover } from "./IndicatorSettingsPopover";
import { cn } from "@/lib/utils";
import {
  IndicatorCategory,
  IndicatorDefinition,
  INDICATOR_CATEGORIES,
  ALL_INDICATORS,
  getIndicatorsByCategory,
  searchIndicators,
} from "@/types/indicatorCategories";
import {
  IndicatorType,
  IndicatorConfig,
  MultiIndicatorType,
  RsiChartParams,
  MacdChartParams,
  BollingerChartParams,
  EmaChartParams,
  SmaChartParams,
  DonchianChartParams,
  WilliamsChartParams,
} from "@/types/trading";

// Icon mapping for categories
const CategoryIcons: Record<IndicatorCategory | "all", React.ReactNode> = {
  all: <LayoutGrid className="h-4 w-4" />,
  favorites: <Star className="h-4 w-4" />,
  trend: <TrendingUp className="h-4 w-4" />,
  oscillators: <Activity className="h-4 w-4" />,
  volatility: <Layers className="h-4 w-4" />,
  support_resistance: <GitBranch className="h-4 w-4" />,
};

interface IndicatorModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  // Active indicators state
  activeIndicators: IndicatorType[];
  onToggleIndicator: (indicator: IndicatorType, active: boolean) => void;
  // SMA params (fast/slow crossover)
  smaParams: SmaChartParams;
  onSmaParamsChange: (params: SmaChartParams) => void;
  // Indicator params (synced with chart)
  rsiParams: RsiChartParams;
  onRsiParamsChange: (params: RsiChartParams) => void;
  macdParams: MacdChartParams;
  onMacdParamsChange: (params: MacdChartParams) => void;
  bollingerParams: BollingerChartParams;
  onBollingerParamsChange: (params: BollingerChartParams) => void;
  emaParams: EmaChartParams;
  onEmaParamsChange: (params: EmaChartParams) => void;
  atrParams: { period: number };
  onAtrParamsChange: (params: { period: number }) => void;
  donchianParams: DonchianChartParams;
  onDonchianParamsChange: (params: DonchianChartParams) => void;
  williamsParams: WilliamsChartParams;
  onWilliamsParamsChange: (params: WilliamsChartParams) => void;
  // Strategy Lab sync
  strategyIndicators: IndicatorConfig[];
  onStrategyIndicatorsChange: (indicators: IndicatorConfig[]) => void;
}

export function IndicatorModal({
  open,
  onOpenChange,
  activeIndicators,
  onToggleIndicator,
  smaParams,
  onSmaParamsChange,
  rsiParams,
  onRsiParamsChange,
  macdParams,
  onMacdParamsChange,
  bollingerParams,
  onBollingerParamsChange,
  emaParams,
  onEmaParamsChange,
  atrParams,
  onAtrParamsChange,
  donchianParams,
  onDonchianParamsChange,
  williamsParams,
  onWilliamsParamsChange,
  strategyIndicators,
  onStrategyIndicatorsChange,
}: IndicatorModalProps) {
  const isMobile = useIsMobile();
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState<IndicatorCategory | "all">("all");
  const [favorites, setFavorites] = useState<string[]>([]);
  const [openSettingsId, setOpenSettingsId] = useState<string | null>(null);

  // Filter indicators based on search and category - exclude S/R (now in header)
  const filteredIndicators = useMemo(() => {
    let results: IndicatorDefinition[];

    if (searchQuery.trim()) {
      results = searchIndicators(searchQuery);
    } else if (selectedCategory === "favorites") {
      results = ALL_INDICATORS.filter((ind) => favorites.includes(ind.id));
    } else if (selectedCategory === "support_resistance") {
      // S/R is now in header, show empty for this category
      results = [];
    } else {
      results = getIndicatorsByCategory(selectedCategory);
    }

    // Filter out S/R type from all results
    return results.filter((ind) => ind.type !== "sr");
  }, [searchQuery, selectedCategory, favorites]);

  // Check if an indicator is active
  const isIndicatorActive = (indicator: IndicatorDefinition): boolean => {
    if (indicator.type === "ma") {
      return activeIndicators.includes("sma");
    }
    // Map 'boll' to 'bollinger' for activeIndicators check
    const indicatorType = indicator.type === "boll" ? "bollinger" : indicator.type;
    return activeIndicators.includes(indicatorType as IndicatorType);
  };

  // Toggle favorite
  const toggleFavorite = (id: string) => {
    setFavorites((prev) => (prev.includes(id) ? prev.filter((f) => f !== id) : [...prev, id]));
  };

  // Get default params for indicator type
  const getDefaultParams = (type: MultiIndicatorType): IndicatorConfig["params"] => {
    switch (type) {
      case "rsi":
        return {
          rsi_period: rsiParams.period,
          overbought: rsiParams.overbought,
          oversold: rsiParams.oversold,
        };
      case "macd":
        return {
          fast_ema: macdParams.fast,
          slow_ema: macdParams.slow,
          signal_period: macdParams.signal,
        };
      case "boll":
        return { bb_period: bollingerParams.period, bb_std: bollingerParams.std };
      case "ma":
        return { fast_period: smaParams.fast, slow_period: smaParams.slow };
      case "ema":
        return { fast_period: emaParams.fast, slow_period: emaParams.slow };
      case "atr":
        return { atr_period: 14 };
      case "sr":
        return { sensitivity: 0.5, style: "breakout" };
      default:
        return {};
    }
  };

  // Get label for indicator type
  const getIndicatorLabel = (type: MultiIndicatorType): string => {
    const labels: Record<MultiIndicatorType, string> = {
      rsi: "RSI",
      macd: "MACD",
      boll: "Bollinger Bands",
      ma: "SMA",
      ema: "EMA",
      atr: "ATR",
      sr: "Support/Resistance",
    };
    return labels[type] || type;
  };

  // Add indicator to Strategy Lab
  const addToStrategyLab = (type: MultiIndicatorType) => {
    const newConfig: IndicatorConfig = {
      id: `${type}-${Date.now()}`,
      type,
      label: getIndicatorLabel(type),
      params: getDefaultParams(type),
    };
    onStrategyIndicatorsChange([...strategyIndicators, newConfig]);
  };

  // Remove indicator from Strategy Lab
  const removeFromStrategyLab = (type: MultiIndicatorType) => {
    onStrategyIndicatorsChange(strategyIndicators.filter((ind) => ind.type !== type));
  };

  // Handle indicator click - toggle on/off
  const handleIndicatorClick = (indicator: IndicatorDefinition) => {
    const isActive = isIndicatorActive(indicator);

    if (indicator.type === "ma") {
      if (isActive) {
        onToggleIndicator("sma", false);
        removeFromStrategyLab("ma");
      } else {
        onToggleIndicator("sma", true);
        addToStrategyLab("ma");
      }
    } else if (indicator.type === "boll") {
      if (isActive) {
        onToggleIndicator("bollinger", false);
        removeFromStrategyLab("boll");
      } else {
        onToggleIndicator("bollinger", true);
        addToStrategyLab("boll");
      }
    } else {
      const chartType = indicator.type as IndicatorType;
      if (isActive) {
        onToggleIndicator(chartType, false);
        removeFromStrategyLab(indicator.type);
      } else {
        onToggleIndicator(chartType, true);
        addToStrategyLab(indicator.type);
      }
    }
  };

  // Handle remove button click
  const handleRemoveIndicator = (indicator: IndicatorDefinition, e: React.MouseEvent) => {
    e.stopPropagation();
    handleIndicatorClick(indicator); // Reuse toggle logic
  };

  // Settings are now handled by IndicatorSettingsPopover component

  // Categories for sidebar - exclude support_resistance (now in header)
  const categories: (IndicatorCategory | "all")[] = [
    "all",
    "favorites",
    "trend",
    "oscillators",
    "volatility",
  ];

  const categoryButtons = categories.map((cat) => {
    const isAll = cat === "all";
    const label = isAll ? "All" : INDICATOR_CATEGORIES[cat].label;
    const count = isAll
      ? ALL_INDICATORS.length
      : cat === "favorites"
        ? favorites.length
        : getIndicatorsByCategory(cat).length;

    return (
      <button
        key={cat}
        onClick={() => {
          setSelectedCategory(cat);
          setSearchQuery("");
        }}
        className={cn(
          isMobile
            ? "flex items-center gap-1.5 whitespace-nowrap rounded-full border px-3 py-1.5 text-xs transition-colors"
            : "flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm transition-colors",
          selectedCategory === cat
            ? isMobile
              ? "border-primary/30 bg-primary/10 font-medium text-primary"
              : "bg-primary/10 font-medium text-primary"
            : isMobile
              ? "border-border/50 text-foreground hover:bg-secondary/50"
              : "text-foreground hover:bg-secondary/50",
        )}
      >
        {CategoryIcons[cat]}
        <span className={isMobile ? "" : "flex-1 text-left"}>{label}</span>
        {!isMobile && <span className="text-xs text-muted-foreground">{count}</span>}
      </button>
    );
  });

  const indicatorList = (
    <>
      {filteredIndicators.length === 0 ? (
        <div className="py-8 text-center text-sm text-muted-foreground">
          {selectedCategory === "favorites"
            ? "No favorites yet. Click the star icon to add indicators to favorites."
            : "No indicators found"}
        </div>
      ) : (
        <div className="space-y-0.5">
          {filteredIndicators.map((indicator) => {
            const isActive = isIndicatorActive(indicator);
            const isFavorite = favorites.includes(indicator.id);

            return (
              <div
                key={indicator.id}
                className={cn(
                  "group flex items-center gap-3 rounded-md px-3 py-2.5 transition-colors",
                  isActive
                    ? "border border-primary/20 bg-primary/10"
                    : "border border-transparent hover:bg-secondary/50",
                )}
              >
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    toggleFavorite(indicator.id);
                  }}
                  className={cn(
                    "shrink-0 transition-colors",
                    isFavorite ? "text-amber-500" : "text-muted-foreground/50 hover:text-amber-500",
                  )}
                >
                  <Star className={cn("h-4 w-4", isFavorite && "fill-current")} />
                </button>

                <button
                  onClick={() => handleIndicatorClick(indicator)}
                  className="min-w-0 flex-1 text-left"
                >
                  <div className="flex items-center gap-2">
                    <span className="truncate text-sm font-medium">{indicator.name}</span>
                    {indicator.isNew && (
                      <Badge
                        variant="secondary"
                        className="bg-primary/20 px-1.5 py-0 text-[10px] text-primary"
                      >
                        NEW
                      </Badge>
                    )}
                    {indicator.isBeta && (
                      <Badge variant="secondary" className="px-1.5 py-0 text-[10px]">
                        BETA
                      </Badge>
                    )}
                  </div>
                  <p className="mt-0.5 truncate text-xs text-muted-foreground">
                    {indicator.description}
                  </p>
                </button>

                <div className="flex shrink-0 items-center gap-1">
                  {isActive && (
                    <>
                      <IndicatorSettingsPopover
                        indicator={indicator}
                        open={openSettingsId === indicator.id}
                        onOpenChange={(settingsOpen) =>
                          setOpenSettingsId(settingsOpen ? indicator.id : null)
                        }
                        smaParams={smaParams}
                        onSmaParamsChange={onSmaParamsChange}
                        rsiParams={rsiParams}
                        onRsiParamsChange={onRsiParamsChange}
                        macdParams={macdParams}
                        onMacdParamsChange={onMacdParamsChange}
                        bollingerParams={bollingerParams}
                        onBollingerParamsChange={onBollingerParamsChange}
                        emaParams={emaParams}
                        onEmaParamsChange={onEmaParamsChange}
                        atrParams={atrParams}
                        onAtrParamsChange={onAtrParamsChange}
                        donchianParams={donchianParams}
                        onDonchianParamsChange={onDonchianParamsChange}
                        williamsParams={williamsParams}
                        onWilliamsParamsChange={onWilliamsParamsChange}
                        strategyIndicators={strategyIndicators}
                        onStrategyIndicatorsChange={onStrategyIndicatorsChange}
                      />
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-7 w-7 text-muted-foreground hover:text-destructive"
                        onClick={(e) => handleRemoveIndicator(indicator, e)}
                      >
                        <X className="h-3.5 w-3.5" />
                      </Button>
                    </>
                  )}
                  {!isActive && (
                    <Button
                      variant="ghost"
                      size="sm"
                      className={cn(
                        "h-7 text-xs",
                        isMobile
                          ? "opacity-100"
                          : "opacity-0 transition-opacity group-hover:opacity-100",
                      )}
                      onClick={() => handleIndicatorClick(indicator)}
                    >
                      Add
                    </Button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </>
  );

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        className={cn(
          "flex flex-col gap-0 overflow-hidden p-0",
          isMobile ? "h-[85vh] max-w-[calc(100vw-2rem)]" : "h-[70vh] max-w-3xl",
        )}
      >
        <DialogHeader className="shrink-0 border-b border-border px-4 py-3">
          <DialogTitle className="text-base font-medium">Indicators</DialogTitle>
        </DialogHeader>

        {isMobile ? (
          /* ── Mobile: horizontal pill categories + stacked list ── */
          <div className="flex min-h-0 flex-1 flex-col">
            <div className="scrollbar-thin shrink-0 overflow-x-auto border-b border-border bg-secondary/10 px-3 py-2">
              <div className="flex gap-1.5">{categoryButtons}</div>
            </div>
            <div className="shrink-0 border-b border-border p-3">
              <div className="relative">
                <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  placeholder="Search indicators..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="h-9 bg-secondary/30 pl-9"
                />
                {searchQuery && (
                  <button
                    onClick={() => setSearchQuery("")}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                  >
                    <X className="h-4 w-4" />
                  </button>
                )}
              </div>
            </div>
            <ScrollArea className="flex-1">
              <div className="p-2">{indicatorList}</div>
            </ScrollArea>
          </div>
        ) : (
          /* ── Desktop: sidebar + content ── */
          <div className="flex min-h-0 flex-1">
            <div className="w-48 shrink-0 border-r border-border bg-secondary/20">
              <ScrollArea className="h-full">
                <div className="space-y-0.5 p-2">{categoryButtons}</div>
              </ScrollArea>
            </div>
            <div className="flex min-w-0 flex-1 flex-col">
              <div className="shrink-0 border-b border-border p-3">
                <div className="relative">
                  <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                  <Input
                    placeholder="Search indicators..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    className="h-9 bg-secondary/30 pl-9"
                  />
                  {searchQuery && (
                    <button
                      onClick={() => setSearchQuery("")}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  )}
                </div>
              </div>
              <ScrollArea className="flex-1">
                <div className="p-2">{indicatorList}</div>
              </ScrollArea>
            </div>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
