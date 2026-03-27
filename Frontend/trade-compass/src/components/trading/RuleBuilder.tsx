import { useState } from "react";
import { Plus, X, ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  type IndicatorConfig,
  type TradeRule,
  type RuleCondition,
  type SignalCondition,
  type LogicOperator,
  INDICATOR_SIGNALS,
} from "@/types/trading";
import { cn } from "@/lib/utils";

interface RuleBuilderProps {
  label: string;
  labelColor?: "bullish" | "bearish" | "neutral";
  rule: TradeRule;
  indicators: IndicatorConfig[];
  filterDirection?: "long" | "short" | "exit";
  onChange: (rule: TradeRule) => void;
  /** Optional slot to render indicator selector */
  emptySlot?: React.ReactNode;
  /** Custom label for the add condition button */
  addConditionLabel?: string;
}

export function RuleBuilder({
  label,
  labelColor = "neutral",
  rule,
  indicators,
  filterDirection,
  onChange,
  emptySlot,
  addConditionLabel,
}: RuleBuilderProps) {
  // Get available signals based on active indicators
  const getAvailableSignals = () => {
    const signals: {
      indicatorId: string;
      indicatorLabel: string;
      condition: SignalCondition;
      conditionLabel: string;
    }[] = [];

    indicators.forEach((ind) => {
      const indSignals = INDICATOR_SIGNALS[ind.type] || [];
      indSignals
        .filter((sig) => !filterDirection || sig.direction === filterDirection)
        .forEach((sig) => {
          signals.push({
            indicatorId: ind.id,
            indicatorLabel: ind.label,
            condition: sig.value,
            conditionLabel: sig.label,
          });
        });
    });

    return signals;
  };

  const availableSignals = getAvailableSignals();

  const handleAddCondition = () => {
    if (availableSignals.length === 0) return;

    const firstSignal = availableSignals[0];
    const newCondition: RuleCondition = {
      id: `cond-${Date.now()}`,
      indicatorId: firstSignal.indicatorId,
      condition: firstSignal.condition,
    };

    onChange({
      ...rule,
      conditions: [...rule.conditions, newCondition],
    });
  };

  const handleRemoveCondition = (conditionId: string) => {
    onChange({
      ...rule,
      conditions: rule.conditions.filter((c) => c.id !== conditionId),
    });
  };

  const handleUpdateCondition = (
    conditionId: string,
    indicatorId: string,
    condition: SignalCondition,
  ) => {
    onChange({
      ...rule,
      conditions: rule.conditions.map((c) =>
        c.id === conditionId ? { ...c, indicatorId, condition } : c,
      ),
    });
  };

  const handleLogicChange = (logic: LogicOperator) => {
    onChange({ ...rule, logic });
  };

  const labelColorClass = {
    bullish: "text-bullish",
    bearish: "text-bearish",
    neutral: "text-foreground",
  }[labelColor];

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <Label className={cn("text-xs font-medium uppercase tracking-wider", labelColorClass)}>
          {label}
        </Label>
        {rule.conditions.length > 1 && (
          <Select value={rule.logic} onValueChange={(v) => handleLogicChange(v as LogicOperator)}>
            <SelectTrigger className="h-7 w-20 text-xs">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="AND">AND</SelectItem>
              <SelectItem value="OR">OR</SelectItem>
            </SelectContent>
          </Select>
        )}
      </div>

      {/* Always show indicator selector first */}
      {emptySlot && <div className="mb-2">{emptySlot}</div>}

      {/* Then show conditions */}
      <div className="space-y-1.5">
        {rule.conditions.map((cond, idx) => (
          <div key={cond.id} className="flex flex-wrap items-center gap-1.5">
            {idx > 0 && (
              <span className="w-8 text-center text-[10px] text-muted-foreground">
                {rule.logic}
              </span>
            )}
            <div className={cn("flex flex-1 items-center gap-1", idx === 0 && "ml-0")}>
              <ConditionSelect
                condition={cond}
                availableSignals={availableSignals}
                onChange={(indicatorId, condition) =>
                  handleUpdateCondition(cond.id, indicatorId, condition)
                }
              />
              <button
                onClick={() => handleRemoveCondition(cond.id)}
                className="rounded p-1 text-muted-foreground hover:bg-secondary/50 hover:text-destructive"
              >
                <X className="h-3 w-3" />
              </button>
            </div>
          </div>
        ))}

        {/* Add condition button - below conditions */}
        {availableSignals.length > 0 && rule.conditions.length < 3 && (
          <Button
            variant="ghost"
            size="sm"
            onClick={handleAddCondition}
            className="h-6 px-2 text-[10px] text-muted-foreground hover:text-foreground"
          >
            <Plus className="mr-1 h-3 w-3" />
            {addConditionLabel || "Add Condition"}
          </Button>
        )}

        {/* Empty state - only when no indicators AND no conditions */}
        {rule.conditions.length === 0 && !emptySlot && (
          <div className="text-[10px] italic text-muted-foreground">
            No conditions set
            {availableSignals.length > 0 && (
              <button onClick={handleAddCondition} className="ml-2 text-primary hover:underline">
                + Add one
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

// Condition dropdown selector
interface ConditionSelectProps {
  condition: RuleCondition;
  availableSignals: {
    indicatorId: string;
    indicatorLabel: string;
    condition: SignalCondition;
    conditionLabel: string;
  }[];
  onChange: (indicatorId: string, condition: SignalCondition) => void;
}

function ConditionSelect({ condition, availableSignals, onChange }: ConditionSelectProps) {
  const selectedKey = `${condition.indicatorId}:${condition.condition}`;

  return (
    <Select
      value={selectedKey}
      onValueChange={(val) => {
        const [indicatorId, cond] = val.split(":");
        onChange(indicatorId, cond as SignalCondition);
      }}
    >
      <SelectTrigger className="h-8 min-w-0 flex-1 text-xs">
        <SelectValue placeholder="Select signal..." />
      </SelectTrigger>
      <SelectContent>
        {availableSignals.map((sig) => (
          <SelectItem
            key={`${sig.indicatorId}:${sig.condition}`}
            value={`${sig.indicatorId}:${sig.condition}`}
          >
            <span className="flex items-center gap-1.5">
              <span className="text-muted-foreground">{sig.indicatorLabel}</span>
              <ArrowRight className="h-2.5 w-2.5 text-muted-foreground" />
              <span>{sig.conditionLabel}</span>
            </span>
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

// Exit rules: fixed TP/SL + opposite signal toggle + time limit
interface ExitRuleBuilderProps {
  tp: number | null;
  sl: number | null;
  oppositeSignal: boolean;
  onTpChange: (val: number | null) => void;
  onSlChange: (val: number | null) => void;
  onOppositeSignalChange: (val: boolean) => void;
  maxHoldingCandles?: number;
  onMaxHoldingChange: (val: number | undefined) => void;
  oppositeSignalDescLong?: string;
  oppositeSignalDescShort?: string;
}

export function ExitRuleBuilder({
  tp,
  sl,
  oppositeSignal,
  onTpChange,
  onSlChange,
  onOppositeSignalChange,
  maxHoldingCandles,
  onMaxHoldingChange,
  oppositeSignalDescLong,
  oppositeSignalDescShort,
}: ExitRuleBuilderProps) {
  const [enableTp, setEnableTp] = useState(tp !== null);
  const [enableSl, setEnableSl] = useState(sl !== null);
  const [enableTimeLimit, setEnableTimeLimit] = useState(maxHoldingCandles !== undefined);

  const handleToggleTp = () => {
    if (enableTp) {
      onTpChange(null);
    } else {
      onTpChange(2.0);
    }
    setEnableTp(!enableTp);
  };

  const handleToggleSl = () => {
    if (enableSl) {
      onSlChange(null);
    } else {
      onSlChange(1.0);
    }
    setEnableSl(!enableSl);
  };

  const handleToggleTimeLimit = () => {
    if (enableTimeLimit) {
      onMaxHoldingChange(undefined);
    } else {
      onMaxHoldingChange(200);
    }
    setEnableTimeLimit(!enableTimeLimit);
  };

  return (
    <div className="space-y-3">
      <Label className="text-xs font-medium uppercase tracking-wider">Exit Rules</Label>

      {/* Take Profit */}
      <div className="space-y-2">
        <label className="flex cursor-pointer items-center gap-2">
          <input
            type="checkbox"
            checked={enableTp}
            onChange={handleToggleTp}
            className="rounded border-border"
          />
          <span className="text-xs">Take Profit</span>
        </label>

        {enableTp && (
          <div className="pl-4">
            <div className="flex items-center gap-2">
              <input
                type="number"
                step={0.1}
                value={tp ?? ""}
                onChange={(e) => onTpChange(Number(e.target.value))}
                className="h-7 w-24 rounded-md border border-input bg-background px-2 font-mono text-xs"
                min={0.1}
              />
              <span className="text-[10px] text-muted-foreground">%</span>
            </div>
          </div>
        )}
      </div>

      {/* Stop Loss */}
      <div className="space-y-2">
        <label className="flex cursor-pointer items-center gap-2">
          <input
            type="checkbox"
            checked={enableSl}
            onChange={handleToggleSl}
            className="rounded border-border"
          />
          <span className="text-xs">Stop Loss</span>
        </label>

        {enableSl && (
          <div className="pl-4">
            <div className="flex items-center gap-2">
              <input
                type="number"
                step={0.1}
                value={sl ?? ""}
                onChange={(e) => onSlChange(Number(e.target.value))}
                className="h-7 w-24 rounded-md border border-input bg-background px-2 font-mono text-xs"
                min={0.1}
              />
              <span className="text-[10px] text-muted-foreground">%</span>
            </div>
          </div>
        )}
      </div>

      {/* Exit on Opposite Signal */}
      <div className="space-y-2">
        <label className="flex cursor-pointer items-center gap-2">
          <input
            type="checkbox"
            checked={oppositeSignal}
            onChange={() => onOppositeSignalChange(!oppositeSignal)}
            className="rounded border-border"
          />
          <span className="text-xs">Exit on indicator signal</span>
        </label>

        {oppositeSignal && (oppositeSignalDescLong || oppositeSignalDescShort) && (
          <div className="space-y-0.5 pl-4">
            {oppositeSignalDescLong && (
              <div className="text-[10px] text-muted-foreground">
                Close long when:{" "}
                <span className="text-foreground/80">{oppositeSignalDescLong}</span>
              </div>
            )}
            {oppositeSignalDescShort && (
              <div className="text-[10px] text-muted-foreground">
                Close short when:{" "}
                <span className="text-foreground/80">{oppositeSignalDescShort}</span>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Time limit toggle */}
      <div className="space-y-2">
        <label className="flex cursor-pointer items-center gap-2">
          <input
            type="checkbox"
            checked={enableTimeLimit}
            onChange={handleToggleTimeLimit}
            className="rounded border-border"
          />
          <span className="text-xs">Time/Candle limit</span>
        </label>

        {enableTimeLimit && maxHoldingCandles !== undefined && (
          <div className="pl-4">
            <input
              type="number"
              value={maxHoldingCandles}
              onChange={(e) => onMaxHoldingChange(Number(e.target.value))}
              className="h-7 w-24 rounded-md border border-input bg-background px-2 font-mono text-xs"
              min={1}
              max={1000}
            />
            <span className="ml-2 text-[10px] text-muted-foreground">candles</span>
          </div>
        )}
      </div>
    </div>
  );
}
