import { useCallback, useEffect, useState } from "react";
import { authFetch } from "@/lib/authFetch";
import { useAuth } from "@/contexts/AuthContext";
import { logger } from "@/lib/logger";
import { track } from "@/lib/analytics";

interface UseFeatureInterestReturn {
  isInterested: boolean;
  isLoading: boolean;
  registerInterest: () => Promise<void>;
}

export function useFeatureInterest(featureKey: string): UseFeatureInterestReturn {
  const { user } = useAuth();
  const [isInterested, setIsInterested] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    authFetch("/user/feature-interest")
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (
          !cancelled &&
          data?.interests?.some((i: { feature_key: string }) => i.feature_key === featureKey)
        ) {
          setIsInterested(true);
        }
      })
      .catch((err: unknown) => logger.warn("Failed to check feature interest:", err));
    return () => {
      cancelled = true;
    };
  }, [user, featureKey]);

  const registerInterest = useCallback(async () => {
    if (!user || isInterested) return;
    setIsLoading(true);
    try {
      const res = await authFetch("/user/feature-interest", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ feature_key: featureKey }),
      });
      if (res.ok) {
        setIsInterested(true);
        track("feature_interest_registered", { feature_key: featureKey });
      }
    } catch (err: unknown) {
      logger.warn("Failed to register feature interest:", err);
    } finally {
      setIsLoading(false);
    }
  }, [user, featureKey, isInterested]);

  return { isInterested, isLoading, registerInterest };
}
