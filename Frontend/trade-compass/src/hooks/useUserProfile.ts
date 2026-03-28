import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { authFetch } from "@/lib/authFetch";
import { logger } from "@/lib/logger";
import type { UserProfile, UserProfileResponse } from "@/types/userProfile";

const PROFILE_QUERY_KEY = ["userProfile"] as const;

async function fetchUserProfile(): Promise<UserProfileResponse | null> {
  const response = await authFetch("/user/profile", { method: "GET" });

  if (response.status === 404) {
    return null;
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({ detail: response.statusText }));
    const detail = errorData?.detail ?? `Failed to fetch profile (${response.status})`;
    throw new Error(detail);
  }

  return response.json() as Promise<UserProfileResponse>;
}

async function saveUserProfile(profile: UserProfile): Promise<UserProfileResponse> {
  logger.log("=== SAVE USER PROFILE ===");
  const response = await authFetch("/user/profile", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(profile),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({ detail: response.statusText }));
    const detail = errorData?.detail ?? `Failed to save profile (${response.status})`;
    throw new Error(detail);
  }

  return response.json() as Promise<UserProfileResponse>;
}

export interface UseUserProfileReturn {
  profile: UserProfileResponse | null;
  isLoading: boolean;
  error: Error | null;
  saveProfile: (profile: UserProfile) => Promise<UserProfileResponse>;
  isSaving: boolean;
}

export function useUserProfile(): UseUserProfileReturn {
  const queryClient = useQueryClient();

  const {
    data: profile = null,
    isLoading,
    error,
  } = useQuery({
    queryKey: PROFILE_QUERY_KEY,
    queryFn: fetchUserProfile,
    retry: false,
    staleTime: 5 * 60 * 1000,
  });

  const mutation = useMutation({
    mutationFn: saveUserProfile,
    onSuccess: (data) => {
      queryClient.setQueryData(PROFILE_QUERY_KEY, data);
      logger.log("User profile saved successfully");
    },
    onError: (err) => {
      logger.warn("Failed to save user profile:", err);
    },
  });

  return {
    profile,
    isLoading,
    error: error instanceof Error ? error : null,
    saveProfile: mutation.mutateAsync,
    isSaving: mutation.isPending,
  };
}
