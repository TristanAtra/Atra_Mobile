import { useState } from "react";
import { Plus, X, BookmarkX } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import type { SavedSymbol } from "@/types/userAppState";

interface SymbolPanelProps {
  symbol: string;
  savedSymbols: SavedSymbol[];
  onSymbolChange: (symbol: string) => void;
  onAddCurrentSymbol: () => void;
  onRemoveSymbol: (symbol: string) => void;
  onAddSymbol: (symbol: string, name?: string) => void;
}

export function SymbolPanel({
  symbol,
  savedSymbols,
  onSymbolChange,
  onRemoveSymbol,
  onAddSymbol,
}: SymbolPanelProps) {
  const [inputValue, setInputValue] = useState("");

  const trimmed = inputValue.trim().toUpperCase();
  const isDuplicate = savedSymbols.some((s) => s.symbol === trimmed);

  const handleSubmit = () => {
    if (!trimmed || isDuplicate) return;
    onAddSymbol(trimmed);
    setInputValue("");
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter") handleSubmit();
  };

  return (
    <div className="flex flex-1 flex-col gap-2 overflow-y-auto p-2">
      {/* Search / add input */}
      <div className="flex gap-1">
        <Input
          data-testid="watchlist-symbol-input"
          value={inputValue}
          onChange={(e) => setInputValue(e.target.value.toUpperCase())}
          onKeyDown={handleKeyDown}
          placeholder="Add symbol…"
          className="h-7 flex-1 font-mono text-xs uppercase"
          aria-label="Enter a ticker symbol to add to watchlist"
        />
        <Button
          data-testid="watchlist-add-button"
          variant="outline"
          size="icon"
          className="h-7 w-7 shrink-0"
          onClick={handleSubmit}
          disabled={!trimmed || isDuplicate}
          aria-label="Add symbol to watchlist"
        >
          <Plus className="h-3.5 w-3.5" />
        </Button>
      </div>

      {/* Watchlist items */}
      {savedSymbols.length === 0 ? (
        <div className="mt-4 flex flex-col items-center gap-2 px-1 text-center">
          <BookmarkX className="h-6 w-6 text-muted-foreground/40" />
          <p className="text-[11px] leading-snug text-muted-foreground">
            Add symbols to start building your watchlist
          </p>
        </div>
      ) : (
        savedSymbols.map((item) => (
          <div
            key={item.symbol}
            className={cn(
              "group flex items-center gap-1 rounded-md",
              symbol === item.symbol && "bg-primary/15",
            )}
          >
            <button
              type="button"
              data-testid={`watchlist-item-${item.symbol}`}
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
              data-testid={`watchlist-remove-${item.symbol}`}
              onClick={(e) => {
                e.stopPropagation();
                onRemoveSymbol(item.symbol);
              }}
              className="shrink-0 rounded p-1.5 text-muted-foreground hover:bg-destructive/10 hover:text-destructive focus:outline-none focus:ring-2 focus:ring-ring"
              aria-label={`Remove ${item.symbol} from watchlist`}
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ))
      )}
    </div>
  );
}
