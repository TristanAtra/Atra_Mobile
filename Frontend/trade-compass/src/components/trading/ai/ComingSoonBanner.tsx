import { useState } from "react";
import { Bell, Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { track } from "@/lib/analytics";

const STORAGE_KEY = "atra-waitlist-email";

interface ComingSoonBannerProps {
  feature?: string;
}

export function ComingSoonBanner({
  feature = "I'll paper-trade this for you",
}: ComingSoonBannerProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [email, setEmail] = useState("");
  const [confirmed, setConfirmed] = useState(() => !!localStorage.getItem(STORAGE_KEY));

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!email.trim()) return;
    track("waitlist_signup", { feature, email });
    localStorage.setItem(STORAGE_KEY, email);
    setConfirmed(true);
  };

  if (confirmed) {
    return (
      <div className="mt-2 flex items-center gap-1.5 rounded-lg border border-border/40 bg-primary/5 px-3 py-2 text-xs text-muted-foreground">
        <Check className="h-3.5 w-3.5 shrink-0 text-primary" />
        <span>You're on the list!</span>
      </div>
    );
  }

  return (
    <div className="mt-2 rounded-lg border border-border/40 bg-primary/5 px-3 py-2 text-xs">
      {!isExpanded ? (
        <div className="flex items-center gap-1.5">
          <Bell className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
          <span className="text-muted-foreground">Coming soon: {feature}.</span>
          <button
            type="button"
            onClick={() => setIsExpanded(true)}
            className="ml-auto text-primary hover:underline"
            aria-label="Get notified about this feature"
          >
            Get notified
          </button>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="flex gap-1.5">
          <Input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="your@email.com"
            className="h-7 text-xs"
            aria-label="Email for waitlist"
          />
          <Button type="submit" size="sm" variant="secondary" className="h-7 shrink-0">
            Notify me
          </Button>
        </form>
      )}
    </div>
  );
}
