import { Bell, Check, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/contexts/AuthContext";
import { useFeatureInterest } from "@/hooks/useFeatureInterest";

interface ComingSoonBannerProps {
  featureKey?: string;
  featureLabel?: string;
}

export function ComingSoonBanner({
  featureKey = "paper_trading",
  featureLabel = "I'll paper-trade this for you",
}: ComingSoonBannerProps) {
  const { user } = useAuth();
  const { isInterested, isLoading, registerInterest } = useFeatureInterest(featureKey);

  if (isInterested) {
    return (
      <div className="mt-2 flex items-center gap-1.5 rounded-lg border border-border/40 bg-primary/5 px-3 py-2 text-xs text-muted-foreground">
        <Check className="h-3.5 w-3.5 shrink-0 text-primary" />
        <span>You'll be notified when this is ready!</span>
      </div>
    );
  }

  return (
    <div className="mt-2 rounded-lg border border-border/40 bg-primary/5 px-3 py-2 text-xs">
      <div className="flex items-center gap-1.5">
        <Bell className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
        <span className="text-muted-foreground">Coming soon: {featureLabel}.</span>
        <Button
          variant="ghost"
          size="sm"
          className="ml-auto h-6 px-2 text-xs text-primary hover:text-primary/80"
          onClick={registerInterest}
          disabled={!user || isLoading}
          data-testid="notify-me-btn"
        >
          {isLoading ? <Loader2 className="h-3 w-3 animate-spin" /> : "Notify me"}
        </Button>
      </div>
    </div>
  );
}
