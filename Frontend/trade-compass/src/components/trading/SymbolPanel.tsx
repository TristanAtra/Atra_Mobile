import { Plus, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { SYMBOL_LIST } from "@/hooks/useDashboardState";
import type { SavedSymbol } from "@/types/userAppState";

interface SymbolPanelProps {
  symbol: string;
  savedSymbols: SavedSymbol[];
  onSymbolChange: (symbol: string) => void;
  onAddCurrentSymbol: () => void;
  onRemoveSymbol: (symbol: string) => void;
}

export function SymbolPanel({
  symbol,
  savedSymbols,
  onSymbolChange,
  onAddCurrentSymbol,
  onRemoveSymbol,
}: SymbolPanelProps) {
  return (
    <div className="flex flex-1 flex-col gap-2 overflow-y-auto p-2">
      <Button
        variant="outline"
        size="sm"
        className="w-full gap-1.5 text-xs"
        onClick={onAddCurrentSymbol}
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
            onClick={() => onSymbolChange(item.symbol)}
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
                onClick={() => onSymbolChange(item.symbol)}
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
                  onRemoveSymbol(item.symbol);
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
}
