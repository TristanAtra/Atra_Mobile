import { useEffect, useState, useCallback } from "react";
import { useAuth } from "@/contexts/AuthContext";
import { supabase } from "@/lib/supabase";
import type { UserAppStatePayload } from "@/types/userAppState";

type UseUserAppStateResult = {
  payload: UserAppStatePayload | null;
  loading: boolean;
  error: Error | null;
  save: (payload: UserAppStatePayload) => Promise<void>;
};

export function useUserAppState(): UseUserAppStateResult {
  const { user } = useAuth();
  const [payload, setPayload] = useState<UserAppStatePayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);

  useEffect(() => {
    if (!user) {
      setPayload(null);
      setLoading(false);
      setError(null);
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);

    (async () => {
      try {
        const { data, error: err } = await supabase
          .from("user_app_state")
          .select("payload")
          .eq("user_id", user.id)
          .maybeSingle();
        if (cancelled) return;
        setError(err ? new Error(err.message) : null);
        setPayload(data?.payload ?? null);
      } catch (e) {
        if (cancelled) return;
        setError(e instanceof Error ? e : new Error(String(e)));
        setPayload(null);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [user?.id]);

  const save = useCallback(
    async (nextPayload: UserAppStatePayload) => {
      if (!user) return;

      const { error: err } = await supabase.from("user_app_state").upsert(
        {
          user_id: user.id,
          payload: nextPayload,
          updated_at: new Date().toISOString(),
        },
        { onConflict: "user_id" },
      );

      if (err) {
        throw new Error(err.message);
      }

      setPayload(nextPayload);
    },
    [user?.id],
  );

  return { payload, loading, error, save };
}
