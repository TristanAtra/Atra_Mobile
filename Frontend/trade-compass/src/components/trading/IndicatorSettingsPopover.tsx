import React, { useState, useEffect, useRef } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Settings } from "lucide-react";
import {
  IndicatorConfig,
  RsiChartParams,
  MacdChartParams,
  BollingerChartParams,
  EmaChartParams,
  SmaChartParams,
  DonchianChartParams,
  WilliamsChartParams,
} from "@/types/trading";
import { IndicatorDefinition } from "@/types/indicatorCategories";

interface IndicatorSettingsPopoverProps {
  indicator: IndicatorDefinition;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  // SMA
  smaParams: SmaChartParams;
  onSmaParamsChange: (params: SmaChartParams) => void;
  // Params
  rsiParams: RsiChartParams;
  onRsiParamsChange: (params: RsiChartParams) => void;
  macdParams: MacdChartParams;
  onMacdParamsChange: (params: MacdChartParams) => void;
  bollingerParams: BollingerChartParams;
  onBollingerParamsChange: (params: BollingerChartParams) => void;
  emaParams: EmaChartParams;
  onEmaParamsChange: (params: EmaChartParams) => void;
  atrParams?: { period: number };
  onAtrParamsChange?: (params: { period: number }) => void;
  donchianParams?: DonchianChartParams;
  onDonchianParamsChange?: (params: DonchianChartParams) => void;
  williamsParams?: WilliamsChartParams;
  onWilliamsParamsChange?: (params: WilliamsChartParams) => void;
  // Strategy sync
  strategyIndicators: IndicatorConfig[];
  onStrategyIndicatorsChange: (indicators: IndicatorConfig[]) => void;
}

export function IndicatorSettingsPopover({
  indicator,
  open,
  onOpenChange,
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
}: IndicatorSettingsPopoverProps) {
  // Local state for staged editing
  const [localRsi, setLocalRsi] = useState(rsiParams);
  const [localMacd, setLocalMacd] = useState(macdParams);
  const [localBollinger, setLocalBollinger] = useState(bollingerParams);
  const [localMaFast, setLocalMaFast] = useState(10);
  const [localMaSlow, setLocalMaSlow] = useState(20);
  const [localEmaFast, setLocalEmaFast] = useState(12);
  const [localEmaSlow, setLocalEmaSlow] = useState(26);
  const [localAtrPeriod, setLocalAtrPeriod] = useState(14);
  const [localDonchianPeriod, setLocalDonchianPeriod] = useState(20);
  const [localWilliamsPeriod, setLocalWilliamsPeriod] = useState(14);
  const [localWilliamsOversold, setLocalWilliamsOversold] = useState(-80);
  const [localWilliamsOverbought, setLocalWilliamsOverbought] = useState(-20);

  // Track previous open state to only sync on first open
  const wasOpenRef = useRef(false);

  // Sync local state only when popover first opens (not on every prop change)
  useEffect(() => {
    if (open && !wasOpenRef.current) {
      setLocalRsi(rsiParams);
      setLocalMacd(macdParams);
      setLocalBollinger(bollingerParams);

      // MA values from strategy or lines
      const maIndicator = strategyIndicators.find((ind) => ind.type === "ma");
      if (maIndicator) {
        setLocalMaFast(maIndicator.params.fast_period ?? 10);
        setLocalMaSlow(maIndicator.params.slow_period ?? 20);
      } else {
        setLocalMaFast(smaParams.fast);
        setLocalMaSlow(smaParams.slow);
      }

      // EMA values from strategy or chart params
      const emaIndicator = strategyIndicators.find((ind) => ind.type === "ema");
      if (emaIndicator) {
        setLocalEmaFast(emaIndicator.params.fast_period ?? 12);
        setLocalEmaSlow(emaIndicator.params.slow_period ?? 26);
      } else {
        setLocalEmaFast(emaParams.fast);
        setLocalEmaSlow(emaParams.slow);
      }

      // ATR values from strategy or chart params
      const atrIndicator = strategyIndicators.find((ind) => ind.type === "atr");
      if (atrIndicator) {
        setLocalAtrPeriod(atrIndicator.params.atr_period ?? 14);
      } else if (atrParams) {
        setLocalAtrPeriod(atrParams.period);
      }

      // Donchian values from strategy or chart params
      const donchianIndicator = strategyIndicators.find((ind) => ind.type === "donchian");
      if (donchianIndicator) {
        setLocalDonchianPeriod(donchianIndicator.params.dc_period ?? 20);
      } else if (donchianParams) {
        setLocalDonchianPeriod(donchianParams.period);
      }

      // Williams %R values from strategy or chart params
      const williamsIndicator = strategyIndicators.find((ind) => ind.type === "williams");
      if (williamsIndicator) {
        setLocalWilliamsPeriod(williamsIndicator.params.wr_period ?? 14);
        setLocalWilliamsOversold(williamsIndicator.params.oversold ?? -80);
        setLocalWilliamsOverbought(williamsIndicator.params.overbought ?? -20);
      } else if (williamsParams) {
        setLocalWilliamsPeriod(williamsParams.period ?? 14);
        setLocalWilliamsOversold(williamsParams.oversold ?? -80);
        setLocalWilliamsOverbought(williamsParams.overbought ?? -20);
      }
    }
    wasOpenRef.current = open;
  }, [
    open,
    rsiParams,
    macdParams,
    bollingerParams,
    emaParams,
    atrParams,
    donchianParams,
    williamsParams,
    strategyIndicators,
    smaParams,
  ]);

  // Apply changes for each indicator type
  const handleApply = () => {
    switch (indicator.type) {
      case "rsi":
        onRsiParamsChange(localRsi);
        // Also update strategy indicators
        const rsiInd = strategyIndicators.find((ind) => ind.type === "rsi");
        if (rsiInd) {
          onStrategyIndicatorsChange(
            strategyIndicators.map((ind) =>
              ind.id === rsiInd.id
                ? {
                    ...ind,
                    params: {
                      ...ind.params,
                      rsi_period: localRsi.period,
                      overbought: localRsi.overbought,
                      oversold: localRsi.oversold,
                    },
                  }
                : ind,
            ),
          );
        }
        break;

      case "macd":
        onMacdParamsChange(localMacd);
        const macdInd = strategyIndicators.find((ind) => ind.type === "macd");
        if (macdInd) {
          onStrategyIndicatorsChange(
            strategyIndicators.map((ind) =>
              ind.id === macdInd.id
                ? {
                    ...ind,
                    params: {
                      ...ind.params,
                      fast_ema: localMacd.fast,
                      slow_ema: localMacd.slow,
                      signal_period: localMacd.signal,
                    },
                  }
                : ind,
            ),
          );
        }
        break;

      case "boll":
        onBollingerParamsChange(localBollinger);
        const bollInd = strategyIndicators.find((ind) => ind.type === "boll");
        if (bollInd) {
          onStrategyIndicatorsChange(
            strategyIndicators.map((ind) =>
              ind.id === bollInd.id
                ? {
                    ...ind,
                    params: {
                      ...ind.params,
                      bb_period: localBollinger.period,
                      bb_std: localBollinger.std,
                    },
                  }
                : ind,
            ),
          );
        }
        break;

      case "ma":
        // Find strategy MA indicator
        const maIndicator = strategyIndicators.find((ind) => ind.type === "ma");
        // Guardrails: ensure positive ints and fast < slow
        let fast = Number(localMaFast);
        let slow = Number(localMaSlow);
        if (!Number.isFinite(fast)) fast = 10;
        if (!Number.isFinite(slow)) slow = 20;
        fast = Math.max(1, Math.floor(fast));
        slow = Math.max(1, Math.floor(slow));
        if (fast >= slow) {
          const a = fast;
          fast = slow;
          slow = Math.max(a, slow + 1);
          if (fast >= slow) slow = fast + 1;
        }

        onSmaParamsChange({ fast, slow });
        if (maIndicator) {
          // Update strategy indicators
          onStrategyIndicatorsChange(
            strategyIndicators.map((ind) =>
              ind.id === maIndicator.id
                ? { ...ind, params: { ...ind.params, fast_period: fast, slow_period: slow } }
                : ind,
            ),
          );
        }
        break;

      case "ema": {
        // Guardrails: ensure positive ints and fast < slow
        let fast = Number(localEmaFast);
        let slow = Number(localEmaSlow);
        if (!Number.isFinite(fast)) fast = 12;
        if (!Number.isFinite(slow)) slow = 26;
        fast = Math.max(1, Math.floor(fast));
        slow = Math.max(1, Math.floor(slow));
        if (fast >= slow) {
          const a = fast;
          fast = slow;
          slow = Math.max(a, slow + 1);
          if (fast >= slow) slow = fast + 1;
        }

        onEmaParamsChange({ fast, slow });

        const emaInd = strategyIndicators.find((ind) => ind.type === "ema");
        if (emaInd) {
          onStrategyIndicatorsChange(
            strategyIndicators.map((ind) =>
              ind.id === emaInd.id
                ? { ...ind, params: { ...ind.params, fast_period: fast, slow_period: slow } }
                : ind,
            ),
          );
        }
        break;
      }

      case "atr": {
        let period = Number(localAtrPeriod);
        if (!Number.isFinite(period) || period < 1) period = 14;
        if (onAtrParamsChange) {
          onAtrParamsChange({ period });
        }
        const atrInd = strategyIndicators.find((ind) => ind.type === "atr");
        if (atrInd) {
          onStrategyIndicatorsChange(
            strategyIndicators.map((ind) =>
              ind.id === atrInd.id
                ? { ...ind, params: { ...ind.params, atr_period: period } }
                : ind,
            ),
          );
        }
        break;
      }

      case "donchian": {
        let period = Number(localDonchianPeriod);
        if (!Number.isFinite(period) || period < 1) period = 20;
        if (onDonchianParamsChange) {
          onDonchianParamsChange({ period });
        }
        const donchianInd = strategyIndicators.find((ind) => ind.type === "donchian");
        if (donchianInd) {
          onStrategyIndicatorsChange(
            strategyIndicators.map((ind) =>
              ind.id === donchianInd.id
                ? { ...ind, params: { ...ind.params, dc_period: period } }
                : ind,
            ),
          );
        }
        break;
      }

      case "williams": {
        let period = Number(localWilliamsPeriod);
        let oversold = Number(localWilliamsOversold);
        let overbought = Number(localWilliamsOverbought);
        if (!Number.isFinite(period) || period < 1) period = 14;
        if (!Number.isFinite(oversold)) oversold = -80;
        if (!Number.isFinite(overbought)) overbought = -20;
        if (onWilliamsParamsChange) {
          onWilliamsParamsChange({ period, oversold, overbought });
        }
        const williamsInd = strategyIndicators.find((ind) => ind.type === "williams");
        if (williamsInd) {
          onStrategyIndicatorsChange(
            strategyIndicators.map((ind) =>
              ind.id === williamsInd.id
                ? { ...ind, params: { ...ind.params, wr_period: period, oversold, overbought } }
                : ind,
            ),
          );
        }
        break;
      }

      case "obv":
        // OBV doesn't require parameters, so no changes needed
        break;
    }

    onOpenChange(false);
  };

  const renderContent = () => {
    switch (indicator.type) {
      case "rsi":
        return (
          <div className="space-y-4">
            <div className="space-y-2">
              <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                Period
              </Label>
              <Input
                type="number"
                value={localRsi.period}
                onChange={(e) => setLocalRsi({ ...localRsi, period: Number(e.target.value) })}
                className="h-9 font-mono text-sm"
                min={2}
                max={100}
              />
            </div>
            <div className="space-y-2">
              <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                Overbought
              </Label>
              <Input
                type="number"
                value={localRsi.overbought}
                onChange={(e) => setLocalRsi({ ...localRsi, overbought: Number(e.target.value) })}
                className="h-9 font-mono text-sm"
                min={50}
                max={100}
              />
            </div>
            <div className="space-y-2">
              <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                Oversold
              </Label>
              <Input
                type="number"
                value={localRsi.oversold}
                onChange={(e) => setLocalRsi({ ...localRsi, oversold: Number(e.target.value) })}
                className="h-9 font-mono text-sm"
                min={0}
                max={50}
              />
            </div>
          </div>
        );

      case "macd":
        return (
          <div className="space-y-4">
            <div className="space-y-2">
              <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                Fast EMA
              </Label>
              <Input
                type="number"
                value={localMacd.fast}
                onChange={(e) => setLocalMacd({ ...localMacd, fast: Number(e.target.value) })}
                className="h-9 font-mono text-sm"
                min={2}
                max={50}
              />
            </div>
            <div className="space-y-2">
              <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                Slow EMA
              </Label>
              <Input
                type="number"
                value={localMacd.slow}
                onChange={(e) => setLocalMacd({ ...localMacd, slow: Number(e.target.value) })}
                className="h-9 font-mono text-sm"
                min={2}
                max={100}
              />
            </div>
            <div className="space-y-2">
              <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                Signal Period
              </Label>
              <Input
                type="number"
                value={localMacd.signal}
                onChange={(e) => setLocalMacd({ ...localMacd, signal: Number(e.target.value) })}
                className="h-9 font-mono text-sm"
                min={2}
                max={50}
              />
            </div>
          </div>
        );

      case "boll":
        return (
          <div className="space-y-4">
            <div className="space-y-2">
              <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                Period
              </Label>
              <Input
                type="number"
                value={localBollinger.period}
                onChange={(e) =>
                  setLocalBollinger({ ...localBollinger, period: Number(e.target.value) })
                }
                className="h-9 font-mono text-sm"
                min={2}
                max={100}
              />
            </div>
            <div className="space-y-2">
              <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                Std Dev
              </Label>
              <Input
                type="number"
                step={0.1}
                value={localBollinger.std}
                onChange={(e) =>
                  setLocalBollinger({ ...localBollinger, std: Number(e.target.value) })
                }
                className="h-9 font-mono text-sm"
                min={0.5}
                max={5}
              />
            </div>
          </div>
        );

      case "ma":
        return (
          <div className="space-y-4">
            <div className="space-y-2">
              <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                Fast Period
              </Label>
              <Input
                type="number"
                value={localMaFast}
                onChange={(e) => setLocalMaFast(Number(e.target.value))}
                className="h-9 font-mono text-sm"
                min={2}
                max={100}
              />
            </div>
            <div className="space-y-2">
              <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                Slow Period
              </Label>
              <Input
                type="number"
                value={localMaSlow}
                onChange={(e) => setLocalMaSlow(Number(e.target.value))}
                className="h-9 font-mono text-sm"
                min={2}
                max={200}
              />
            </div>
          </div>
        );

      case "ema":
        return (
          <div className="space-y-4">
            <div className="space-y-2">
              <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                Fast Period
              </Label>
              <Input
                type="number"
                value={localEmaFast}
                onChange={(e) => setLocalEmaFast(Number(e.target.value))}
                className="h-9 font-mono text-sm"
                min={1}
                max={200}
              />
            </div>
            <div className="space-y-2">
              <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                Slow Period
              </Label>
              <Input
                type="number"
                value={localEmaSlow}
                onChange={(e) => setLocalEmaSlow(Number(e.target.value))}
                className="h-9 font-mono text-sm"
                min={1}
                max={400}
              />
            </div>
          </div>
        );

      case "atr":
        return (
          <div className="space-y-4">
            <div className="space-y-2">
              <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                Period
              </Label>
              <Input
                type="number"
                value={localAtrPeriod}
                onChange={(e) => setLocalAtrPeriod(Number(e.target.value))}
                className="h-9 font-mono text-sm"
                min={1}
                max={500}
              />
            </div>
          </div>
        );

      case "donchian":
        return (
          <div className="space-y-4">
            <div className="space-y-2">
              <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                Period
              </Label>
              <Input
                type="number"
                value={localDonchianPeriod}
                onChange={(e) => setLocalDonchianPeriod(Number(e.target.value))}
                className="h-9 font-mono text-sm"
                min={1}
                max={500}
              />
            </div>
          </div>
        );

      case "williams":
        return (
          <div className="space-y-4">
            <div className="space-y-2">
              <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                Period
              </Label>
              <Input
                type="number"
                value={localWilliamsPeriod}
                onChange={(e) => setLocalWilliamsPeriod(Number(e.target.value))}
                className="h-9 font-mono text-sm"
                min={1}
                max={500}
              />
            </div>
            <div className="space-y-2">
              <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                Oversold
              </Label>
              <Input
                type="number"
                value={localWilliamsOversold}
                onChange={(e) => setLocalWilliamsOversold(Number(e.target.value))}
                className="h-9 font-mono text-sm"
                min={-100}
                max={0}
              />
            </div>
            <div className="space-y-2">
              <Label className="text-xs uppercase tracking-wide text-muted-foreground">
                Overbought
              </Label>
              <Input
                type="number"
                value={localWilliamsOverbought}
                onChange={(e) => setLocalWilliamsOverbought(Number(e.target.value))}
                className="h-9 font-mono text-sm"
                min={-100}
                max={0}
              />
            </div>
          </div>
        );

      case "obv":
        return (
          <div className="space-y-4">
            <p className="text-sm text-muted-foreground">
              OBV (On-Balance Volume) is a cumulative volume indicator that doesn't require any
              parameters.
            </p>
          </div>
        );

      default:
        return null;
    }
  };

  return (
    <Popover open={open} onOpenChange={onOpenChange}>
      <PopoverTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className="h-7 w-7"
          onClick={(e) => e.stopPropagation()}
        >
          <Settings className="h-3.5 w-3.5" />
        </Button>
      </PopoverTrigger>
      <PopoverContent
        className="w-56 p-4"
        align="end"
        onPointerDownOutside={(e) => e.preventDefault()}
        onInteractOutside={(e) => e.preventDefault()}
      >
        <div className="space-y-4">
          <div className="border-b border-border pb-2 text-sm font-medium">
            {indicator.name} Settings
          </div>

          {renderContent()}

          <Button onClick={handleApply} className="h-9 w-full" size="sm">
            Apply
          </Button>
        </div>
      </PopoverContent>
    </Popover>
  );
}
