import { useMutation } from "@tanstack/react-query";
import { authFetch } from "@/lib/authFetch";
import { logger } from "@/lib/logger";
import type { AgentModelMode } from "@/types/ai";
import type { UserProfile } from "@/types/userProfile";

interface FullAnalysisRequest {
  symbol: string;
  timeframe: string;
  user_profile?: UserProfile;
  model_mode?: AgentModelMode;
}

export interface FullAnalysisResponse {
  symbol: string;
  timeframe: string;
  analysis: string;
}

async function runFullAnalysis(params: FullAnalysisRequest): Promise<FullAnalysisResponse> {
  logger.log("=== FULL ANALYSIS REQUEST ===");
  logger.log("Symbol:", params.symbol, "Timeframe:", params.timeframe);

  const response = await authFetch(`/ai/full-analysis`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({ detail: response.statusText }));
    const detail = errorData?.detail ?? `Full analysis failed (${response.status})`;
    throw new Error(detail);
  }

  const result: FullAnalysisResponse = await response.json();
  logger.log("=== FULL ANALYSIS RESULT ===");
  logger.log("Length:", result.analysis.length);
  return result;
}

export function useFullAnalysis() {
  return useMutation({
    mutationFn: runFullAnalysis,
  });
}
