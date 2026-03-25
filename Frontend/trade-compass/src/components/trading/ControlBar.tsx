import { useState, useRef, useEffect } from "react";
import {
  Search,
  ChevronDown,
  ChevronUp,
  Activity,
  Star,
  TrendingUp,
  Beaker,
  CandlestickChart,
  BarChart3,
  LineChart,
} from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { IndicatorModal } from "./IndicatorModal";
import {
  TIMEFRAMES_VISIBLE,
  type ChartType,
  type IndicatorType,
  type RsiChartParams,
  type MacdChartParams,
  type BollingerChartParams,
  type EmaChartParams,
  type SmaChartParams,
  type DonchianChartParams,
  type WilliamsChartParams,
  type IndicatorConfig,
} from "@/types/trading";
import { cn } from "@/lib/utils";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";

interface ControlBarProps {
  symbol: string;
  onSymbolChange: (symbol: string) => void;
  timeframe: string;
  onTimeframeChange: (tf: string) => void;
  activeIndicators: IndicatorType[];
  onIndicatorsChange: (indicators: IndicatorType[]) => void;
  smaParams: SmaChartParams;
  onSmaParamsChange: (params: SmaChartParams) => void;
  // S/R Settings
  showSRLines: boolean;
  onShowSRLinesChange: (show: boolean) => void;
  sensitivity: number;
  onSensitivityChange: (value: number) => void;
  supportOffset: number;
  onSupportOffsetChange: (value: number) => void;
  resistanceOffset: number;
  onResistanceOffsetChange: (value: number) => void;
  // Custom indicator params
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
  // Chart type (candlestick, bar, line)
  chartType?: ChartType;
  onChartTypeChange?: (type: ChartType) => void;
  // Strategy Lab panel (open from header)
  onOpenStrategyLab?: () => void;
  // Save current symbol to user list (star button)
  onSaveSymbol?: () => void;
  isSymbolSaved?: boolean;
  /** Additional CSS classes for the root wrapper */
  className?: string;
  /** "horizontal" (desktop header) or "vertical" (mobile menu sheet) */
  layout?: "horizontal" | "vertical";
}

export function ControlBar({
  symbol,
  onSymbolChange,
  timeframe,
  onTimeframeChange,
  activeIndicators,
  onIndicatorsChange,
  smaParams,
  onSmaParamsChange,
  showSRLines,
  onShowSRLinesChange,
  sensitivity,
  onSensitivityChange,
  supportOffset,
  onSupportOffsetChange,
  resistanceOffset,
  onResistanceOffsetChange,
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
  chartType = "candlestick",
  onChartTypeChange,
  onOpenStrategyLab,
  onSaveSymbol,
  isSymbolSaved = false,
  className,
  layout = "horizontal",
}: ControlBarProps) {
  const isVertical = layout === "vertical";
  const [searchInput, setSearchInput] = useState(symbol);
  const [isSearchOpen, setIsSearchOpen] = useState(false);
  const [isIndicatorModalOpen, setIsIndicatorModalOpen] = useState(false);
  const [isSRPopoverOpen, setIsSRPopoverOpen] = useState(false);
  const [isChartTypeOpen, setIsChartTypeOpen] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (isSearchOpen && inputRef.current) {
      inputRef.current.focus();
      inputRef.current.select();
    }
  }, [isSearchOpen]);

  useEffect(() => {
    setSearchInput(symbol);
  }, [symbol]);

  // Helper function to format symbol input
  const formatSymbolInput = (input: string): string => {
    // Remove spaces and convert to uppercase
    let formatted = input.trim().replace(/\s+/g, "").toUpperCase();

    // Auto-format common patterns
    // Forex: If 6 letters, assume it's a currency pair
    if (formatted.length === 6 && /^[A-Z]{6}$/.test(formatted)) {
      // Already in correct format (e.g., USDJPY)
      return formatted;
    }

    // Stock: Keep as-is (e.g., AAPL, TSLA)
    if (formatted.length >= 1 && formatted.length <= 5) {
      return formatted;
    }

    // If contains colon, keep as-is (e.g., C:USDJPY, X:BTCUSD)
    if (formatted.includes(":")) {
      return formatted;
    }

    return formatted;
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (searchInput.trim()) {
      const formatted = formatSymbolInput(searchInput);
      onSymbolChange(formatted);
      setIsSearchOpen(false);
    }
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const formatted = formatSymbolInput(e.target.value);
    setSearchInput(formatted);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter") {
      e.preventDefault();
      if (searchInput.trim()) {
        const formatted = formatSymbolInput(searchInput);
        onSymbolChange(formatted);
        setIsSearchOpen(false);
      }
    }
  };

  const symbolSearch = (
    <Popover open={isSearchOpen} onOpenChange={setIsSearchOpen}>
      <PopoverTrigger asChild>
        <Button
          variant="ghost"
          className={cn(
            "font-mono font-semibold text-foreground hover:bg-secondary/50",
            isVertical ? "h-10 w-full justify-start px-3 text-sm" : "h-8 px-3 text-sm",
          )}
        >
          {symbol}
          <ChevronDown className="ml-1 h-3 w-3 text-muted-foreground" />
        </Button>
      </PopoverTrigger>
      <PopoverContent className="w-64 p-3" align="start">
        <form onSubmit={handleSearch} className="space-y-2">
          <div className="relative">
            <Search className="absolute left-2 top-1/2 h-3 w-3 -translate-y-1/2 text-muted-foreground" />
            <Input
              ref={inputRef}
              value={searchInput}
              onChange={handleInputChange}
              onKeyDown={handleKeyDown}
              placeholder=""
              className="h-8 pl-7 font-mono text-xs"
              autoComplete="off"
            />
          </div>
          <div className="pt-1">
            <Button
              type="submit"
              size="sm"
              className="h-7 w-full text-xs"
              disabled={!searchInput.trim()}
            >
              Apply Symbol
            </Button>
          </div>
        </form>
      </PopoverContent>
    </Popover>
  );

  const srPopoverContent = (
    <>
      <div className="mb-3 flex items-center justify-between">
        <Label className="text-xs font-medium">Show S/R Lines</Label>
        <Switch checked={showSRLines} onCheckedChange={onShowSRLinesChange} />
      </div>

      <div className="mb-3 space-y-2 border-b border-border pb-3">
        <Label className="text-xs text-muted-foreground">Level of Detail</Label>
        <div className="flex gap-1">
          {(
            [
              { label: "Low", value: 0.1 },
              { label: "Medium", value: 0.5 },
              { label: "High", value: 1 },
            ] as const
          ).map((opt) => (
            <Button
              key={opt.value}
              variant={sensitivity === opt.value ? "default" : "outline"}
              size="sm"
              className={cn("flex-1 text-xs", isVertical ? "h-9" : "h-7")}
              disabled={!showSRLines}
              onClick={() => onSensitivityChange(opt.value)}
            >
              {opt.label}
            </Button>
          ))}
        </div>
      </div>

      <div className="flex items-center justify-between py-2">
        <span className="text-xs text-muted-foreground">Support Offset</span>
        <div className="flex items-center gap-1">
          <Button
            variant="outline"
            size="icon"
            className={cn(isVertical ? "h-8 w-8" : "h-6 w-6")}
            onClick={() => onSupportOffsetChange(Math.max(-1, supportOffset - 0.05))}
            disabled={!showSRLines}
          >
            <ChevronDown className="h-3 w-3" />
          </Button>
          <span className="w-14 text-center font-mono text-xs">
            {supportOffset >= 0 ? "+" : ""}
            {(supportOffset * 100).toFixed(1)}%
          </span>
          <Button
            variant="outline"
            size="icon"
            className={cn(isVertical ? "h-8 w-8" : "h-6 w-6")}
            onClick={() => onSupportOffsetChange(Math.min(1, supportOffset + 0.05))}
            disabled={!showSRLines}
          >
            <ChevronUp className="h-3 w-3" />
          </Button>
        </div>
      </div>

      <div className="flex items-center justify-between py-2">
        <span className="text-xs text-muted-foreground">Resistance Offset</span>
        <div className="flex items-center gap-1">
          <Button
            variant="outline"
            size="icon"
            className={cn(isVertical ? "h-8 w-8" : "h-6 w-6")}
            onClick={() => onResistanceOffsetChange(Math.max(-1, resistanceOffset - 0.05))}
            disabled={!showSRLines}
          >
            <ChevronDown className="h-3 w-3" />
          </Button>
          <span className="w-14 text-center font-mono text-xs">
            {resistanceOffset >= 0 ? "+" : ""}
            {(resistanceOffset * 100).toFixed(1)}%
          </span>
          <Button
            variant="outline"
            size="icon"
            className={cn(isVertical ? "h-8 w-8" : "h-6 w-6")}
            onClick={() => onResistanceOffsetChange(Math.min(1, resistanceOffset + 0.05))}
            disabled={!showSRLines}
          >
            <ChevronUp className="h-3 w-3" />
          </Button>
        </div>
      </div>

      <Button
        variant="ghost"
        size="sm"
        className="mt-2 w-full text-xs"
        onClick={() => {
          onSensitivityChange(0.5);
          onSupportOffsetChange(0);
          onResistanceOffsetChange(0);
        }}
        disabled={!showSRLines}
      >
        Reset to Defaults
      </Button>
    </>
  );

  const indicatorModal = (
    <IndicatorModal
      open={isIndicatorModalOpen}
      onOpenChange={setIsIndicatorModalOpen}
      activeIndicators={activeIndicators}
      onToggleIndicator={(indicator, active) => {
        if (active) {
          onIndicatorsChange([...activeIndicators, indicator]);
        } else {
          onIndicatorsChange(activeIndicators.filter((i) => i !== indicator));
        }
      }}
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
  );

  if (isVertical) {
    return (
      <div className={cn("flex flex-col gap-3", className)}>
        {/* Symbol */}
        <div>
          <p className="mb-1 text-[10px] font-medium uppercase text-muted-foreground">Symbol</p>
          <div className="flex items-center gap-1">
            {symbolSearch}
            {onSaveSymbol != null && (
              <Button
                variant="ghost"
                size="icon"
                className={cn(
                  "h-10 w-10 shrink-0 text-muted-foreground hover:text-foreground",
                  isSymbolSaved && "text-primary opacity-100",
                )}
                onClick={onSaveSymbol}
                aria-label={isSymbolSaved ? "Remove symbol from list" : "Save symbol to list"}
              >
                <Star className={cn("h-4 w-4", isSymbolSaved && "fill-current")} />
              </Button>
            )}
          </div>
        </div>

        {/* Timeframe */}
        <div>
          <p className="mb-1 text-[10px] font-medium uppercase text-muted-foreground">Timeframe</p>
          <div className="flex flex-wrap gap-1">
            {TIMEFRAMES_VISIBLE.map((tf) => (
              <Button
                key={tf.value}
                variant="ghost"
                size="sm"
                onClick={() => onTimeframeChange(tf.value)}
                className={cn(
                  "h-9 min-w-[3rem] flex-1 font-mono text-xs",
                  timeframe === tf.value
                    ? "bg-primary/20 text-primary hover:bg-primary/30"
                    : "text-muted-foreground hover:text-foreground",
                )}
              >
                {tf.label}
              </Button>
            ))}
          </div>
        </div>

        {/* Chart Type */}
        {onChartTypeChange && (
          <div>
            <p className="mb-1 text-[10px] font-medium uppercase text-muted-foreground">
              Chart Type
            </p>
            <div className="flex gap-1">
              {(
                [
                  {
                    type: "candlestick" as ChartType,
                    icon: CandlestickChart,
                    label: "Candlestick",
                  },
                  { type: "bar" as ChartType, icon: BarChart3, label: "Bar" },
                  { type: "line" as ChartType, icon: LineChart, label: "Line" },
                ] as const
              ).map(({ type, icon: Icon, label }) => (
                <Button
                  key={type}
                  variant="ghost"
                  size="sm"
                  onClick={() => onChartTypeChange(type)}
                  className={cn(
                    "h-9 flex-1 gap-1.5 text-xs",
                    chartType === type
                      ? "bg-primary/10 text-primary"
                      : "text-muted-foreground hover:text-foreground",
                  )}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {label}
                </Button>
              ))}
            </div>
          </div>
        )}

        {/* Indicators */}
        <div>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setIsIndicatorModalOpen(true)}
            className="h-10 w-full justify-start gap-2 px-3 text-xs"
          >
            <Activity className="h-4 w-4" />
            <span>Indicators</span>
            {activeIndicators.length > 0 && (
              <span className="ml-auto rounded bg-primary/20 px-1.5 py-0.5 text-[10px] text-primary">
                {activeIndicators.length}
              </span>
            )}
          </Button>
          {indicatorModal}
        </div>

        {/* Support & Resistance — inline controls instead of popover */}
        <div>
          <p className="mb-1 text-[10px] font-medium uppercase text-muted-foreground">
            Support & Resistance
          </p>
          <div className="rounded-lg border border-border/30 bg-secondary/10 p-3">
            {srPopoverContent}
          </div>
        </div>

        {/* Strategy Lab */}
        {onOpenStrategyLab && (
          <Button
            variant="ghost"
            size="sm"
            onClick={onOpenStrategyLab}
            className="h-10 w-full justify-start gap-2 px-3 text-xs"
          >
            <Beaker className="h-4 w-4 -rotate-90 text-primary" />
            <span>Strategy Lab</span>
          </Button>
        )}
      </div>
    );
  }

  return (
    <div className={cn("flex items-center gap-1", className)}>
      {/* Star (save symbol) + Symbol Button with Search Popover */}
      <div className="flex items-center gap-0.5">
        {onSaveSymbol != null && (
          <Button
            variant="ghost"
            size="icon"
            className={cn(
              "h-8 w-8 shrink-0 text-muted-foreground hover:text-foreground",
              isSymbolSaved && "text-primary opacity-100",
            )}
            onClick={onSaveSymbol}
            aria-label={isSymbolSaved ? "Remove symbol from list" : "Save symbol to list"}
          >
            <Star className={cn("h-3 w-3", isSymbolSaved && "fill-current")} />
          </Button>
        )}
        {symbolSearch}
      </div>

      <div className="ml-1 flex items-center gap-0.5 border-l border-border/50 pl-1">
        {TIMEFRAMES_VISIBLE.map((tf) => (
          <Button
            key={tf.value}
            variant="ghost"
            size="sm"
            onClick={() => onTimeframeChange(tf.value)}
            className={cn(
              "h-7 px-2 font-mono text-xs",
              timeframe === tf.value
                ? "bg-primary/20 text-primary hover:bg-primary/30"
                : "text-muted-foreground hover:text-foreground",
            )}
          >
            {tf.label}
          </Button>
        ))}
      </div>

      {/* Chart Type Dropdown */}
      {onChartTypeChange && (
        <div className="ml-1 border-l border-border/50 pl-1">
          <Popover open={isChartTypeOpen} onOpenChange={setIsChartTypeOpen}>
            <PopoverTrigger asChild>
              <Button variant="ghost" size="sm" className="h-7 gap-1.5 px-2 text-xs">
                {chartType === "bar" ? (
                  <BarChart3 className="h-3.5 w-3.5" />
                ) : chartType === "line" ? (
                  <LineChart className="h-3.5 w-3.5" />
                ) : (
                  <CandlestickChart className="h-3.5 w-3.5" />
                )}
                <ChevronDown className="h-3 w-3 text-muted-foreground" />
              </Button>
            </PopoverTrigger>
            <PopoverContent className="w-40 p-1" align="start">
              {(
                [
                  {
                    type: "candlestick" as ChartType,
                    icon: CandlestickChart,
                    label: "Candlestick",
                  },
                  { type: "bar" as ChartType, icon: BarChart3, label: "Bar (OHLC)" },
                  { type: "line" as ChartType, icon: LineChart, label: "Line" },
                ] as const
              ).map(({ type, icon: Icon, label }) => (
                <button
                  key={type}
                  onClick={() => {
                    onChartTypeChange(type);
                    setIsChartTypeOpen(false);
                  }}
                  className={cn(
                    "flex w-full items-center gap-2 rounded px-2 py-1.5 text-xs transition-colors",
                    chartType === type
                      ? "bg-primary/10 text-primary"
                      : "text-foreground hover:bg-muted",
                  )}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {label}
                </button>
              ))}
            </PopoverContent>
          </Popover>
        </div>
      )}

      <div className="ml-1 border-l border-border/50 pl-1">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => setIsIndicatorModalOpen(true)}
          className="h-7 gap-1.5 px-2 text-xs"
        >
          <Activity className="h-3.5 w-3.5" />
          <span>Indicators</span>
          {activeIndicators.length > 0 && (
            <span className="ml-0.5 rounded bg-primary/20 px-1 text-[10px] text-primary">
              {activeIndicators.length}
            </span>
          )}
        </Button>
        {indicatorModal}
      </div>

      <div className="ml-1 border-l border-border/50 pl-1">
        <Popover open={isSRPopoverOpen} onOpenChange={setIsSRPopoverOpen}>
          <PopoverTrigger asChild>
            <Button
              variant="ghost"
              size="sm"
              className={cn(
                "h-7 gap-1.5 px-2 text-xs",
                showSRLines && "bg-primary/20 text-primary",
              )}
            >
              <svg
                className="h-3.5 w-3.5"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <line x1="3" y1="6" x2="21" y2="6" strokeDasharray="2 2" />
                <path d="M6 12 L9 9 L12 14 L15 10 L18 12" />
                <line x1="3" y1="18" x2="21" y2="18" strokeDasharray="2 2" />
              </svg>
              <span>Support & Resistance</span>
            </Button>
          </PopoverTrigger>
          <PopoverContent className="w-64 p-3" align="start">
            {srPopoverContent}
          </PopoverContent>
        </Popover>
      </div>

      {onOpenStrategyLab && (
        <div className="ml-1 ml-auto border-l border-border/50 pl-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={onOpenStrategyLab}
            className="h-7 gap-1.5 px-2 text-xs"
          >
            <Beaker className="h-3.5 w-3.5 -rotate-90 text-primary" />
            <span>Strategy Lab</span>
          </Button>
        </div>
      )}
    </div>
  );
}
