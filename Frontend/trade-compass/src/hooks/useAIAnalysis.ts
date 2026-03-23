import { useMutation } from "@tanstack/react-query";
import { authFetch } from "@/lib/authFetch";
import { logger } from "@/lib/logger";

interface AIAnalysisRequest {
  symbol: string;
  timeframe: string;
}

export interface AIAnalysisResponse {
  symbol: string;
  timeframe: string;
  analysis: string;
  model: string;
}

async function runAIAnalysis(params: AIAnalysisRequest): Promise<AIAnalysisResponse> {
  logger.log("=== AI ANALYSIS REQUEST ===");
  logger.log("Symbol:", params.symbol, "Timeframe:", params.timeframe);

  const response = await authFetch(`/ai/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({ detail: response.statusText }));
    const detail = errorData?.detail ?? `AI analysis failed (${response.status})`;
    throw new Error(detail);
  }

  const result: AIAnalysisResponse = await response.json();
  logger.log("=== AI ANALYSIS RESULT ===");
  logger.log("Model:", result.model, "Length:", result.analysis.length);
  return result;
}

export function useAIAnalysis() {
  return useMutation({
    mutationFn: runAIAnalysis,
  });
}

interface AskChartRequest {
  symbol: string;
  timeframe: string;
  question: string;
}

export interface AskChartResponse {
  symbol: string;
  timeframe: string;
  question: string;
  answer: string;
  model: string;
}

async function askChart(params: AskChartRequest): Promise<AskChartResponse> {
  logger.log("=== AI ASK REQUEST ===");
  logger.log("Symbol:", params.symbol, "Question:", params.question.slice(0, 80));

  const response = await authFetch(`/ai/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({ detail: response.statusText }));
    const detail = errorData?.detail ?? `AI question failed (${response.status})`;
    throw new Error(detail);
  }

  const result: AskChartResponse = await response.json();
  logger.log("=== AI ASK RESULT ===");
  logger.log("Model:", result.model, "Length:", result.answer.length);
  return result;
}

export function useAskChart() {
  return useMutation({
    mutationFn: askChart,
  });
}
