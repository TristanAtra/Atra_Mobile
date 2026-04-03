import { useState } from "react";
import { Check, Clock, ChevronDown } from "lucide-react";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { Badge } from "@/components/ui/badge";

const ACTIVE_CAPABILITIES = [
  "Read charts & indicators",
  "Run & compare backtests",
  "Scan multiple symbols",
  "Score trade setups",
];

const COMING_SOON_CAPABILITIES = [
  "Paper trading",
  "Price alerts",
  "Morning briefings",
  "Autonomous trading",
];

export function AnalystCapabilities() {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <Collapsible open={isOpen} onOpenChange={setIsOpen}>
      <div className="rounded-lg border border-border/40 bg-card/40 px-3 py-2">
        <CollapsibleTrigger asChild>
          <button
            type="button"
            className="flex w-full items-center justify-between text-xs text-muted-foreground transition-colors hover:text-foreground"
            aria-label="Toggle analyst capabilities"
          >
            <span>Analyst capabilities</span>
            <ChevronDown
              className={`h-3.5 w-3.5 transition-transform duration-200 ${isOpen ? "rotate-180" : ""}`}
            />
          </button>
        </CollapsibleTrigger>
        <CollapsibleContent>
          <div className="mt-2 space-y-2.5">
            <div className="space-y-1">
              {ACTIVE_CAPABILITIES.map((cap) => (
                <div key={cap} className="flex items-center gap-1.5 text-xs">
                  <Check className="h-3 w-3 shrink-0 text-primary" />
                  <span>{cap}</span>
                </div>
              ))}
            </div>
            <div className="space-y-1">
              {COMING_SOON_CAPABILITIES.map((cap) => (
                <div key={cap} className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  <Clock className="h-3 w-3 shrink-0" />
                  <span>{cap}</span>
                  <Badge variant="secondary" className="ml-auto h-4 px-1 text-[10px]">
                    Soon
                  </Badge>
                </div>
              ))}
            </div>
          </div>
        </CollapsibleContent>
      </div>
    </Collapsible>
  );
}
