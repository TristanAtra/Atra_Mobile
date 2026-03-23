import { useState } from "react";
import { TrendingUp, Activity, Layers, GitBranch, ChevronDown, BarChart3 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Slider } from "@/components/ui/slider";
import { Badge } from "@/components/ui/badge";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import type {
  IndicatorType,
  RsiChartParams,
  MacdChartParams,
  BollingerChartParams,
  DonchianChartParams,
  WilliamsChartParams,
} from "@/types/trading";
import { cn } from "@/lib/utils";

interface IndicatorPanelProps {
  // Oscillators & Other Indicators (includes SMA)
  activeIndicators: IndicatorType[];
  onIndicatorsChange: (indicators: IndicatorType[]) => void;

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
  donchianParams: DonchianChartParams;
  onDonchianParamsChange: (params: DonchianChartParams) => void;
  williamsParams: WilliamsChartParams;
  onWilliamsParamsChange: (params: WilliamsChartParams) => void;
}

export function IndicatorPanel({
  activeIndicators,
  onIndicatorsChange,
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
  donchianParams,
  onDonchianParamsChange,
  williamsParams,
  onWilliamsParamsChange,
}: IndicatorPanelProps) {
  const [isOpen, setIsOpen] = useState(false);

  // Section open states
  const [maOpen, setMaOpen] = useState(true);
  const [oscOpen, setOscOpen] = useState(true);
  const [bandsOpen, setBandsOpen] = useState(true);
  const [srOpen, setSrOpen] = useState(true);

  // Calculate total active count
  const activeCount = activeIndicators.length + (showSRLines ? 1 : 0);

  const toggleIndicator = (indicator: IndicatorType) => {
    if (activeIndicators.includes(indicator)) {
      onIndicatorsChange(activeIndicators.filter((i) => i !== indicator));
    } else {
      onIndicatorsChange([...activeIndicators, indicator]);
    }
  };

  const formatOffset = (value: number) => {
    const sign = value >= 0 ? "+" : "";
    return `${sign}${value.toFixed(2)}%`;
  };

  return (
    <Sheet open={isOpen} onOpenChange={setIsOpen}>
      <SheetTrigger asChild>
        <Button
          variant="ghost"
          size="sm"
          className="h-8 gap-2 text-muted-foreground hover:text-foreground"
        >
          <BarChart3 className="h-4 w-4" />
          <span className="text-sm">Indicators</span>
          {activeCount > 0 && (
            <Badge variant="secondary" className="h-5 bg-primary/20 px-1.5 text-xs text-primary">
              {activeCount}
            </Badge>
          )}
        </Button>
      </SheetTrigger>
      <SheetContent className="w-80 overflow-y-auto sm:w-96">
        <SheetHeader className="border-b border-border/50 pb-4">
          <SheetTitle className="flex items-center gap-2">
            <BarChart3 className="h-5 w-5" />
            Indicators
            {activeCount > 0 && (
              <Badge variant="outline" className="ml-2">
                {activeCount} active
              </Badge>
            )}
          </SheetTitle>
        </SheetHeader>

        <div className="space-y-2 py-4">
          {/* Moving Averages Section */}
          <Collapsible open={maOpen} onOpenChange={setMaOpen}>
            <CollapsibleTrigger className="flex w-full items-center justify-between rounded-lg bg-secondary/30 p-3 transition-colors hover:bg-secondary/50">
              <div className="flex items-center gap-2">
                <TrendingUp className="h-4 w-4 text-primary" />
                <span className="text-sm font-medium">Moving Averages</span>
                {activeIndicators.includes("sma") && (
                  <Badge variant="secondary" className="h-5 text-xs">
                    1
                  </Badge>
                )}
              </div>
              <ChevronDown
                className={cn(
                  "h-4 w-4 text-muted-foreground transition-transform",
                  maOpen && "rotate-180",
                )}
              />
            </CollapsibleTrigger>
            <CollapsibleContent className="px-1 pt-2">
              <div className="space-y-2">
                {/* SMA Toggle */}
                <div className="flex items-center justify-between rounded-md border border-border/50 bg-card px-3 py-2">
                  <div className="flex items-center gap-2">
                    <span className="h-3 w-3 rounded-full bg-amber-400" />
                    <span className="text-sm font-medium">Simple MA (SMA)</span>
                  </div>
                  <Switch
                    checked={activeIndicators.includes("sma")}
                    onCheckedChange={() => toggleIndicator("sma")}
                  />
                </div>

                {/* EMA Toggle */}
                <div className="flex items-center justify-between rounded-md border border-border/50 bg-card px-3 py-2">
                  <div className="flex items-center gap-2">
                    <span className="h-3 w-3 rounded-full bg-indigo-400" />
                    <span className="text-sm font-medium">Exponential MA (EMA)</span>
                  </div>
                  <Switch
                    checked={activeIndicators.includes("ema")}
                    onCheckedChange={() => toggleIndicator("ema")}
                  />
                </div>

                {/* ATR Toggle */}
                <div className="flex items-center justify-between rounded-md border border-border/50 bg-card px-3 py-2">
                  <div className="flex items-center gap-2">
                    <span className="h-3 w-3 rounded-full bg-orange-400" />
                    <span className="text-sm font-medium">Average True Range (ATR)</span>
                  </div>
                  <Switch
                    checked={activeIndicators.includes("atr")}
                    onCheckedChange={() => toggleIndicator("atr")}
                  />
                </div>
              </div>
            </CollapsibleContent>
          </Collapsible>

          {/* Oscillators Section */}
          <Collapsible open={oscOpen} onOpenChange={setOscOpen}>
            <CollapsibleTrigger className="flex w-full items-center justify-between rounded-lg bg-secondary/30 p-3 transition-colors hover:bg-secondary/50">
              <div className="flex items-center gap-2">
                <Activity className="h-4 w-4 text-primary" />
                <span className="text-sm font-medium">Oscillators</span>
                {activeIndicators.filter((i) => ["rsi", "macd", "williams", "obv"].includes(i))
                  .length > 0 && (
                  <Badge variant="secondary" className="h-5 text-xs">
                    {
                      activeIndicators.filter((i) => ["rsi", "macd", "williams", "obv"].includes(i))
                        .length
                    }
                  </Badge>
                )}
              </div>
              <ChevronDown
                className={cn(
                  "h-4 w-4 text-muted-foreground transition-transform",
                  oscOpen && "rotate-180",
                )}
              />
            </CollapsibleTrigger>
            <CollapsibleContent className="px-1 pt-2">
              <div className="space-y-3">
                {/* RSI with custom parameters */}
                <div className="space-y-3 rounded-md border border-border/50 bg-card p-3">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium">RSI ({rsiParams.period})</span>
                    <Switch
                      checked={activeIndicators.includes("rsi")}
                      onCheckedChange={() => toggleIndicator("rsi")}
                    />
                  </div>
                  {activeIndicators.includes("rsi") && (
                    <div className="space-y-2 border-t border-border/30 pt-2">
                      <div className="flex items-center gap-2">
                        <Label className="w-20 text-xs text-muted-foreground">Period</Label>
                        <Input
                          type="number"
                          value={rsiParams.period}
                          onChange={(e) =>
                            onRsiParamsChange({
                              ...rsiParams,
                              period: Number(e.target.value) || 14,
                            })
                          }
                          className="h-7 font-mono text-xs"
                          min={2}
                          max={100}
                        />
                      </div>
                      <div className="flex items-center gap-2">
                        <Label className="w-20 text-xs text-muted-foreground">Overbought</Label>
                        <Input
                          type="number"
                          value={rsiParams.overbought}
                          onChange={(e) =>
                            onRsiParamsChange({
                              ...rsiParams,
                              overbought: Number(e.target.value) || 70,
                            })
                          }
                          className="h-7 font-mono text-xs"
                          min={50}
                          max={100}
                        />
                      </div>
                      <div className="flex items-center gap-2">
                        <Label className="w-20 text-xs text-muted-foreground">Oversold</Label>
                        <Input
                          type="number"
                          value={rsiParams.oversold}
                          onChange={(e) =>
                            onRsiParamsChange({
                              ...rsiParams,
                              oversold: Number(e.target.value) || 30,
                            })
                          }
                          className="h-7 font-mono text-xs"
                          min={0}
                          max={50}
                        />
                      </div>
                    </div>
                  )}
                </div>

                {/* MACD with custom parameters */}
                <div className="space-y-3 rounded-md border border-border/50 bg-card p-3">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium">
                      MACD ({macdParams.fast}, {macdParams.slow}, {macdParams.signal})
                    </span>
                    <Switch
                      checked={activeIndicators.includes("macd")}
                      onCheckedChange={() => toggleIndicator("macd")}
                    />
                  </div>
                  {activeIndicators.includes("macd") && (
                    <div className="space-y-2 border-t border-border/30 pt-2">
                      <div className="flex items-center gap-2">
                        <Label className="w-20 text-xs text-muted-foreground">Fast EMA</Label>
                        <Input
                          type="number"
                          value={macdParams.fast}
                          onChange={(e) =>
                            onMacdParamsChange({
                              ...macdParams,
                              fast: Number(e.target.value) || 12,
                            })
                          }
                          className="h-7 font-mono text-xs"
                          min={2}
                          max={50}
                        />
                      </div>
                      <div className="flex items-center gap-2">
                        <Label className="w-20 text-xs text-muted-foreground">Slow EMA</Label>
                        <Input
                          type="number"
                          value={macdParams.slow}
                          onChange={(e) =>
                            onMacdParamsChange({
                              ...macdParams,
                              slow: Number(e.target.value) || 26,
                            })
                          }
                          className="h-7 font-mono text-xs"
                          min={5}
                          max={100}
                        />
                      </div>
                      <div className="flex items-center gap-2">
                        <Label className="w-20 text-xs text-muted-foreground">Signal</Label>
                        <Input
                          type="number"
                          value={macdParams.signal}
                          onChange={(e) =>
                            onMacdParamsChange({
                              ...macdParams,
                              signal: Number(e.target.value) || 9,
                            })
                          }
                          className="h-7 font-mono text-xs"
                          min={2}
                          max={50}
                        />
                      </div>
                    </div>
                  )}
                </div>

                {/* OBV - no parameters needed */}
                <div className="space-y-3 rounded-md border border-border/50 bg-card p-3">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium">OBV</span>
                    <Switch
                      checked={activeIndicators.includes("obv")}
                      onCheckedChange={() => toggleIndicator("obv")}
                    />
                  </div>
                  {activeIndicators.includes("obv") && (
                    <p className="border-t border-border/30 pt-2 text-xs text-muted-foreground">
                      On-Balance Volume (cumulative volume indicator)
                    </p>
                  )}
                </div>
              </div>
            </CollapsibleContent>
          </Collapsible>

          {/* Bands & Channels Section */}
          <Collapsible open={bandsOpen} onOpenChange={setBandsOpen}>
            <CollapsibleTrigger className="flex w-full items-center justify-between rounded-lg bg-secondary/30 p-3 transition-colors hover:bg-secondary/50">
              <div className="flex items-center gap-2">
                <Layers className="h-4 w-4 text-primary" />
                <span className="text-sm font-medium">Bands & Channels</span>
                {activeIndicators.filter((i) => ["bollinger", "donchian"].includes(i)).length >
                  0 && (
                  <Badge variant="secondary" className="h-5 text-xs">
                    {activeIndicators.filter((i) => ["bollinger", "donchian"].includes(i)).length}
                  </Badge>
                )}
              </div>
              <ChevronDown
                className={cn(
                  "h-4 w-4 text-muted-foreground transition-transform",
                  bandsOpen && "rotate-180",
                )}
              />
            </CollapsibleTrigger>
            <CollapsibleContent className="px-1 pt-2">
              <div className="space-y-3">
                {/* Bollinger Bands with custom parameters */}
                <div className="space-y-3 rounded-md border border-border/50 bg-card p-3">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium">
                      Bollinger ({bollingerParams.period}, {bollingerParams.std})
                    </span>
                    <Switch
                      checked={activeIndicators.includes("bollinger")}
                      onCheckedChange={() => toggleIndicator("bollinger")}
                    />
                  </div>
                  {activeIndicators.includes("bollinger") && (
                    <div className="space-y-2 border-t border-border/30 pt-2">
                      <div className="flex items-center gap-2">
                        <Label className="w-20 text-xs text-muted-foreground">Period</Label>
                        <Input
                          type="number"
                          value={bollingerParams.period}
                          onChange={(e) =>
                            onBollingerParamsChange({
                              ...bollingerParams,
                              period: Number(e.target.value) || 20,
                            })
                          }
                          className="h-7 font-mono text-xs"
                          min={5}
                          max={100}
                        />
                      </div>
                      <div className="flex items-center gap-2">
                        <Label className="w-20 text-xs text-muted-foreground">Std Dev</Label>
                        <Input
                          type="number"
                          value={bollingerParams.std}
                          onChange={(e) =>
                            onBollingerParamsChange({
                              ...bollingerParams,
                              std: Number(e.target.value) || 2,
                            })
                          }
                          className="h-7 font-mono text-xs"
                          min={0.5}
                          max={5}
                          step={0.5}
                        />
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </CollapsibleContent>
          </Collapsible>

          {/* Support & Resistance Section */}
          <Collapsible open={srOpen} onOpenChange={setSrOpen}>
            <CollapsibleTrigger className="flex w-full items-center justify-between rounded-lg bg-secondary/30 p-3 transition-colors hover:bg-secondary/50">
              <div className="flex items-center gap-2">
                <GitBranch className="h-4 w-4 text-primary" />
                <span className="text-sm font-medium">Support & Resistance</span>
                {showSRLines && (
                  <Badge variant="secondary" className="h-5 text-xs">
                    ON
                  </Badge>
                )}
              </div>
              <ChevronDown
                className={cn(
                  "h-4 w-4 text-muted-foreground transition-transform",
                  srOpen && "rotate-180",
                )}
              />
            </CollapsibleTrigger>
            <CollapsibleContent className="px-1 pt-2">
              <div className="space-y-4 rounded-md border border-border/50 bg-card p-3">
                {/* Show/Hide Toggle */}
                <div className="flex items-center justify-between">
                  <Label className="text-sm">Show S/R Lines</Label>
                  <Switch checked={showSRLines} onCheckedChange={onShowSRLinesChange} />
                </div>

                <div className="space-y-4 border-t border-border/50 pt-4">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    Detection Settings
                  </h4>

                  {/* Sensitivity Buttons */}
                  <div className="space-y-2">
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
                          className="h-7 flex-1 text-xs"
                          onClick={() => onSensitivityChange(opt.value)}
                        >
                          {opt.label}
                        </Button>
                      ))}
                    </div>
                    <p className="text-[10px] text-muted-foreground">
                      Higher = more levels detected
                    </p>
                  </div>
                </div>

                <div className="space-y-4 border-t border-border/50 pt-4">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    Level Adjustments
                  </h4>

                  {/* Support Offset Slider */}
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <Label className="text-xs text-muted-foreground">Support Offset</Label>
                      <span className="font-mono text-xs text-bullish">
                        {formatOffset(supportOffset)}
                      </span>
                    </div>
                    <Slider
                      value={[supportOffset]}
                      onValueChange={([val]) => onSupportOffsetChange(val)}
                      min={-0.5}
                      max={0.5}
                      step={0.05}
                      className="[&_[role=slider]]:bg-bullish"
                    />
                  </div>

                  {/* Resistance Offset Slider */}
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <Label className="text-xs text-muted-foreground">Resistance Offset</Label>
                      <span className="font-mono text-xs text-bearish">
                        {formatOffset(resistanceOffset)}
                      </span>
                    </div>
                    <Slider
                      value={[resistanceOffset]}
                      onValueChange={([val]) => onResistanceOffsetChange(val)}
                      min={-0.5}
                      max={0.5}
                      step={0.05}
                      className="[&_[role=slider]]:bg-bearish"
                    />
                  </div>
                </div>

                {/* Reset Button */}
                <Button
                  variant="outline"
                  size="sm"
                  className="w-full text-xs"
                  onClick={() => {
                    onSupportOffsetChange(0);
                    onResistanceOffsetChange(0);
                    onSensitivityChange(0.5);
                  }}
                >
                  Reset to Defaults
                </Button>
              </div>
            </CollapsibleContent>
          </Collapsible>
        </div>
      </SheetContent>
    </Sheet>
  );
}
