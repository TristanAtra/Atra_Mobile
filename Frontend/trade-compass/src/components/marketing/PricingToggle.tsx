import { cn } from "@/lib/utils";

interface PricingToggleProps {
  isAnnual: boolean;
  onToggle: (annual: boolean) => void;
}

export function PricingToggle({ isAnnual, onToggle }: PricingToggleProps) {
  return (
    <div className="inline-flex items-center gap-3">
      <div className="inline-flex rounded-full border border-border/60 bg-card p-1">
        <button
          onClick={() => onToggle(false)}
          className={cn(
            "rounded-full px-5 py-1.5 text-sm font-medium transition-all",
            !isAnnual
              ? "bg-foreground text-background shadow-sm"
              : "text-muted-foreground hover:text-foreground",
          )}
          data-testid="pricing-toggle-monthly"
        >
          Monthly
        </button>
        <button
          onClick={() => onToggle(true)}
          className={cn(
            "rounded-full px-5 py-1.5 text-sm font-medium transition-all",
            isAnnual
              ? "bg-foreground text-background shadow-sm"
              : "text-muted-foreground hover:text-foreground",
          )}
          data-testid="pricing-toggle-annual"
        >
          Annual
        </button>
      </div>
      {isAnnual && (
        <span className="rounded-full bg-primary/10 px-3 py-1 font-mono text-xs font-semibold tracking-wide text-primary">
          Save 20%
        </span>
      )}
    </div>
  );
}
