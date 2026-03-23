import { useState } from "react";
import { X, Plus, Settings2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  type IndicatorConfig,
  type MultiIndicatorType,
  type TradingStyle,
  INDICATOR_INFO,
  DEFAULT_INDICATOR_PARAMS,
} from "@/types/trading";
import { cn } from "@/lib/utils";

interface IndicatorSelectorProps {
  indicators: IndicatorConfig[];
  onAdd: (indicator: IndicatorConfig) => void;
  onRemove: (id: string) => void;
  onUpdate: (id: string, params: IndicatorConfig["params"]) => void;
  maxIndicators?: number;
}

const INDICATOR_COLORS: Record<MultiIndicatorType, string> = {
  ma: "bg-amber-500/20 text-amber-400 border-amber-500/30",
  ema: "bg-indigo-500/20 text-indigo-400 border-indigo-500/30",
  atr: "bg-orange-500/20 text-orange-400 border-orange-500/30",
  rsi: "bg-purple-500/20 text-purple-400 border-purple-500/30",
  sr: "bg-cyan-500/20 text-cyan-400 border-cyan-500/30",
  macd: "bg-green-500/20 text-green-400 border-green-500/30",
  boll: "bg-pink-500/20 text-pink-400 border-pink-500/30",
  donchian: "bg-teal-500/20 text-teal-400 border-teal-500/30",
  williams: "bg-violet-500/20 text-violet-400 border-violet-500/30",
  obv: "bg-emerald-500/20 text-emerald-400 border-emerald-500/30",
};

export function IndicatorSelector({
  indicators,
  onAdd,
  onRemove,
  onUpdate,
  maxIndicators = 3,
}: IndicatorSelectorProps) {
  const [addPopoverOpen, setAddPopoverOpen] = useState(false);

  const availableTypes = (Object.keys(INDICATOR_INFO) as MultiIndicatorType[]).filter(
    (type) => !indicators.some((ind) => ind.type === type),
  );

  const handleAddIndicator = (type: MultiIndicatorType) => {
    const newIndicator: IndicatorConfig = {
      id: `${type}-${Date.now()}`,
      type,
      label: INDICATOR_INFO[type].label,
      params: { ...DEFAULT_INDICATOR_PARAMS[type] },
    };
    onAdd(newIndicator);
    setAddPopoverOpen(false);
  };

  const getIndicatorSummary = (ind: IndicatorConfig): string => {
    switch (ind.type) {
      case "ma":
        return `${ind.params.fast_period}/${ind.params.slow_period}`;
      case "ema":
        return `${ind.params.fast_period}/${ind.params.slow_period}`;
      case "atr":
        return `${ind.params.atr_period}`;
      case "rsi":
        return `${ind.params.rsi_period}`;
      case "sr":
        return `${ind.params.sensitivity?.toFixed(1)}`;
      case "macd":
        return `${ind.params.fast_ema}/${ind.params.slow_ema}`;
      case "boll":
        return `${ind.params.bb_period}`;
      case "donchian":
        return `${ind.params.dc_period}`;
      case "williams":
        return `${ind.params.wr_period}`;
      case "obv":
        return "OBV"; // OBV doesn't have parameters
      default:
        return "";
    }
  };

  return (
    <div className="flex flex-wrap items-center gap-2">
      {/* Active Indicator Chips */}
      {indicators.map((ind) => (
        <IndicatorChip
          key={ind.id}
          indicator={ind}
          summary={getIndicatorSummary(ind)}
          colorClass={INDICATOR_COLORS[ind.type]}
          onRemove={() => onRemove(ind.id)}
          onUpdate={(params) => onUpdate(ind.id, params)}
        />
      ))}

      {/* Add Button */}
      {indicators.length < maxIndicators && availableTypes.length > 0 && (
        <Popover open={addPopoverOpen} onOpenChange={setAddPopoverOpen}>
          <PopoverTrigger asChild>
            <Button
              variant="outline"
              size="sm"
              className="h-7 border-dashed border-border/50 px-2 text-xs hover:border-primary/50"
            >
              <Plus className="mr-1 h-3 w-3" />
              Add
            </Button>
          </PopoverTrigger>
          <PopoverContent className="w-48 p-2" align="start">
            <div className="space-y-1">
              {availableTypes.map((type) => (
                <button
                  key={type}
                  onClick={() => handleAddIndicator(type)}
                  className="w-full rounded px-2 py-1.5 text-left text-xs transition-colors hover:bg-secondary/50"
                >
                  <span className="font-medium">{INDICATOR_INFO[type].label}</span>
                  <span className="block text-[10px] text-muted-foreground">
                    {INDICATOR_INFO[type].description}
                  </span>
                </button>
              ))}
            </div>
          </PopoverContent>
        </Popover>
      )}

      {indicators.length === 0 && (
        <span className="text-xs italic text-muted-foreground">No indicators selected</span>
      )}
    </div>
  );
}

// Individual indicator chip with settings popover
interface IndicatorChipProps {
  indicator: IndicatorConfig;
  summary: string;
  colorClass: string;
  onRemove: () => void;
  onUpdate: (params: IndicatorConfig["params"]) => void;
}

function IndicatorChip({ indicator, summary, colorClass, onRemove, onUpdate }: IndicatorChipProps) {
  const [settingsOpen, setSettingsOpen] = useState(false);

  return (
    <div
      className={cn(
        "inline-flex h-7 items-center gap-1 rounded border px-2 text-xs font-medium",
        colorClass,
      )}
    >
      <Popover open={settingsOpen} onOpenChange={setSettingsOpen}>
        <PopoverTrigger asChild>
          <button className="flex items-center gap-1 hover:opacity-80">
            <Settings2 className="h-3 w-3" />
            <span>{indicator.label}</span>
            <span className="font-mono opacity-70">({summary})</span>
          </button>
        </PopoverTrigger>
        <PopoverContent className="w-56" align="start">
          <IndicatorParamsEditor
            indicator={indicator}
            onUpdate={(params) => {
              onUpdate(params);
              setSettingsOpen(false);
            }}
          />
        </PopoverContent>
      </Popover>
      <button
        onClick={(e) => {
          e.stopPropagation();
          onRemove();
        }}
        className="ml-1 hover:opacity-60"
      >
        <X className="h-3 w-3" />
      </button>
    </div>
  );
}

// Parameter editor based on indicator type
interface IndicatorParamsEditorProps {
  indicator: IndicatorConfig;
  onUpdate: (params: IndicatorConfig["params"]) => void;
}

function IndicatorParamsEditor({ indicator, onUpdate }: IndicatorParamsEditorProps) {
  const [params, setParams] = useState(() => {
    // Ensure stable defaults for number inputs (prevents uncontrolled/blank fields)
    if (indicator.type === "ma" || indicator.type === "ema") {
      return {
        ...indicator.params,
        fast_period: indicator.params.fast_period ?? (indicator.type === "ema" ? 12 : 10),
        slow_period: indicator.params.slow_period ?? (indicator.type === "ema" ? 26 : 20),
      };
    }
    if (indicator.type === "atr") {
      return {
        ...indicator.params,
        atr_period: indicator.params.atr_period ?? 14,
      };
    }
    if (indicator.type === "donchian") {
      return {
        ...indicator.params,
        dc_period: indicator.params.dc_period ?? 20,
      };
    }
    if (indicator.type === "williams") {
      return {
        ...indicator.params,
        wr_period: indicator.params.wr_period ?? 14,
        oversold: indicator.params.oversold ?? -80,
        overbought: indicator.params.overbought ?? -20,
      };
    }
    return indicator.params;
  });

  const handleChange = (key: string, value: number | string) => {
    setParams((prev) => ({ ...prev, [key]: value }));
  };

  const handleApply = () => {
    // Guardrails for MA/EMA: ensure fast < slow and both >= 1
    if (indicator.type === "ma" || indicator.type === "ema") {
      let fast = Number(params.fast_period ?? (indicator.type === "ema" ? 12 : 10));
      let slow = Number(params.slow_period ?? (indicator.type === "ema" ? 26 : 20));
      if (!Number.isFinite(fast)) fast = indicator.type === "ema" ? 12 : 10;
      if (!Number.isFinite(slow)) slow = indicator.type === "ema" ? 26 : 20;
      fast = Math.max(1, Math.floor(fast));
      slow = Math.max(1, Math.floor(slow));
      if (fast >= slow) {
        // Auto-fix by swapping; if equal, bump slow by 1
        const a = fast;
        fast = slow;
        slow = Math.max(a, slow + 1);
        if (fast >= slow) slow = fast + 1;
      }
      onUpdate({ ...params, fast_period: fast, slow_period: slow });
      return;
    }

    onUpdate(params);
  };

  return (
    <div className="space-y-3">
      <h4 className="text-sm font-medium">{indicator.label} Settings</h4>

      {indicator.type === "ma" && (
        <div className="grid grid-cols-2 gap-2">
          <div className="space-y-1">
            <Label className="text-[10px] text-muted-foreground">Fast Period</Label>
            <Input
              type="number"
              value={params.fast_period}
              onChange={(e) => handleChange("fast_period", Number(e.target.value))}
              className="h-8 font-mono text-xs"
              min={1}
            />
          </div>
          <div className="space-y-1">
            <Label className="text-[10px] text-muted-foreground">Slow Period</Label>
            <Input
              type="number"
              value={params.slow_period}
              onChange={(e) => handleChange("slow_period", Number(e.target.value))}
              className="h-8 font-mono text-xs"
              min={1}
            />
          </div>
        </div>
      )}

      {indicator.type === "ema" && (
        <div className="grid grid-cols-2 gap-2">
          <div className="space-y-1">
            <Label className="text-[10px] text-muted-foreground">Fast EMA</Label>
            <Input
              type="number"
              value={params.fast_period}
              onChange={(e) => handleChange("fast_period", Number(e.target.value))}
              className="h-8 font-mono text-xs"
              min={1}
            />
          </div>
          <div className="space-y-1">
            <Label className="text-[10px] text-muted-foreground">Slow EMA</Label>
            <Input
              type="number"
              value={params.slow_period}
              onChange={(e) => handleChange("slow_period", Number(e.target.value))}
              className="h-8 font-mono text-xs"
              min={1}
            />
          </div>
        </div>
      )}

      {indicator.type === "atr" && (
        <div className="space-y-2">
          <div className="space-y-1">
            <Label className="text-[10px] text-muted-foreground">Period</Label>
            <Input
              type="number"
              value={params.atr_period}
              onChange={(e) => handleChange("atr_period", Number(e.target.value))}
              className="h-8 font-mono text-xs"
              min={1}
            />
          </div>
        </div>
      )}

      {indicator.type === "donchian" && (
        <div className="space-y-2">
          <div className="space-y-1">
            <Label className="text-[10px] text-muted-foreground">Period</Label>
            <Input
              type="number"
              value={params.dc_period}
              onChange={(e) => handleChange("dc_period", Number(e.target.value))}
              className="h-8 font-mono text-xs"
              min={1}
            />
          </div>
        </div>
      )}

      {indicator.type === "williams" && (
        <div className="space-y-2">
          <div className="space-y-1">
            <Label className="text-[10px] text-muted-foreground">Period</Label>
            <Input
              type="number"
              value={params.wr_period}
              onChange={(e) => handleChange("wr_period", Number(e.target.value))}
              className="h-8 font-mono text-xs"
              min={1}
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div className="space-y-1">
              <Label className="text-[10px] text-muted-foreground">Oversold</Label>
              <Input
                type="number"
                value={params.oversold}
                onChange={(e) => handleChange("oversold", Number(e.target.value))}
                className="h-8 font-mono text-xs"
                min={-100}
                max={0}
              />
            </div>
            <div className="space-y-1">
              <Label className="text-[10px] text-muted-foreground">Overbought</Label>
              <Input
                type="number"
                value={params.overbought}
                onChange={(e) => handleChange("overbought", Number(e.target.value))}
                className="h-8 font-mono text-xs"
                min={-100}
                max={0}
              />
            </div>
          </div>
        </div>
      )}

      {indicator.type === "obv" && (
        <div className="space-y-2">
          <p className="text-xs text-muted-foreground">
            OBV (On-Balance Volume) is a cumulative volume indicator that doesn't require any
            parameters.
          </p>
        </div>
      )}

      {indicator.type === "rsi" && (
        <div className="space-y-2">
          <div className="space-y-1">
            <Label className="text-[10px] text-muted-foreground">RSI Period</Label>
            <Input
              type="number"
              value={params.rsi_period}
              onChange={(e) => handleChange("rsi_period", Number(e.target.value))}
              className="h-8 font-mono text-xs"
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div className="space-y-1">
              <Label className="text-[10px] text-muted-foreground">Overbought</Label>
              <Input
                type="number"
                value={params.overbought}
                onChange={(e) => handleChange("overbought", Number(e.target.value))}
                className="h-8 font-mono text-xs"
              />
            </div>
            <div className="space-y-1">
              <Label className="text-[10px] text-muted-foreground">Oversold</Label>
              <Input
                type="number"
                value={params.oversold}
                onChange={(e) => handleChange("oversold", Number(e.target.value))}
                className="h-8 font-mono text-xs"
              />
            </div>
          </div>
        </div>
      )}

      {indicator.type === "sr" && (
        <div className="space-y-2">
          <div className="space-y-1">
            <Label className="text-[10px] text-muted-foreground">Sensitivity</Label>
            <Input
              type="number"
              min={0.1}
              max={1}
              step={0.1}
              value={params.sensitivity}
              onChange={(e) => {
                const v = Number(e.target.value);
                handleChange(
                  "sensitivity",
                  Number.isFinite(v) ? Math.max(0.1, Math.min(1, v)) : 0.5,
                );
              }}
              className="h-8 font-mono text-xs"
            />
          </div>
          <div className="space-y-1">
            <Label className="text-[10px] text-muted-foreground">Style</Label>
            <Select
              value={params.style || "breakout"}
              onValueChange={(v) => handleChange("style", v as TradingStyle)}
            >
              <SelectTrigger className="h-8 text-xs">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="breakout">Trend Following</SelectItem>
                <SelectItem value="reversal">Mean Reversion</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>
      )}

      {indicator.type === "macd" && (
        <div className="space-y-2">
          <div className="grid grid-cols-2 gap-2">
            <div className="space-y-1">
              <Label className="text-[10px] text-muted-foreground">Fast EMA</Label>
              <Input
                type="number"
                value={params.fast_ema}
                onChange={(e) => handleChange("fast_ema", Number(e.target.value))}
                className="h-8 font-mono text-xs"
              />
            </div>
            <div className="space-y-1">
              <Label className="text-[10px] text-muted-foreground">Slow EMA</Label>
              <Input
                type="number"
                value={params.slow_ema}
                onChange={(e) => handleChange("slow_ema", Number(e.target.value))}
                className="h-8 font-mono text-xs"
              />
            </div>
          </div>
          <div className="space-y-1">
            <Label className="text-[10px] text-muted-foreground">Signal Period</Label>
            <Input
              type="number"
              value={params.signal_period}
              onChange={(e) => handleChange("signal_period", Number(e.target.value))}
              className="h-8 font-mono text-xs"
            />
          </div>
        </div>
      )}

      {indicator.type === "boll" && (
        <div className="grid grid-cols-2 gap-2">
          <div className="space-y-1">
            <Label className="text-[10px] text-muted-foreground">Period</Label>
            <Input
              type="number"
              value={params.bb_period}
              onChange={(e) => handleChange("bb_period", Number(e.target.value))}
              className="h-8 font-mono text-xs"
            />
          </div>
          <div className="space-y-1">
            <Label className="text-[10px] text-muted-foreground">Std Dev</Label>
            <Input
              type="number"
              step={0.5}
              value={params.bb_std}
              onChange={(e) => handleChange("bb_std", Number(e.target.value))}
              className="h-8 font-mono text-xs"
            />
          </div>
        </div>
      )}

      <Button size="sm" className="h-7 w-full text-xs" onClick={handleApply}>
        Apply
      </Button>
    </div>
  );
}
