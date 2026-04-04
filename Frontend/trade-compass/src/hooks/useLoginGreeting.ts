import { useEffect, useState } from "react";
import { authFetch } from "@/lib/authFetch";
import { logger } from "@/lib/logger";
import type { SavedSymbol } from "@/types/userAppState";
import type { UserProfile } from "@/types/userProfile";

const SESSION_KEY = "atra-greeting-generated";

export function useLoginGreeting(
  savedSymbols: SavedSymbol[],
  timeframe: string,
  userProfile: UserProfile | null,
): { greeting: string | null; isGreetingLoading: boolean } {
  const [greeting, setGreeting] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const hasSymbols = savedSymbols.length > 0;

  useEffect(() => {
    if (sessionStorage.getItem(SESSION_KEY)) return;
    if (!hasSymbols) return;

    const symbols = savedSymbols.map((s) => s.symbol);
    setIsLoading(true);

    authFetch("/ai/greeting", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        watchlist_symbols: symbols.slice(0, 8),
        timeframe,
        user_profile: userProfile,
      }),
    })
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data?.greeting) {
          setGreeting(data.greeting);
          sessionStorage.setItem(SESSION_KEY, "true");
        }
      })
      .catch((err) => {
        logger.warn("Login greeting failed (best-effort):", err);
      })
      .finally(() => setIsLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hasSymbols]);

  return { greeting, isGreetingLoading: isLoading };
}
