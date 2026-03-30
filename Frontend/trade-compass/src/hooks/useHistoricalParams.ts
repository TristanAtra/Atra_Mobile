import { useQuery } from "@tanstack/react-query";
import { authFetch } from "@/lib/authFetch";
import { logger } from "@/lib/logger";

/** One strategy row from GET /historical-params/{symbol}/{timeframe} */
export interface HistoricalParamsRow {
  ticker: string;
  best_strategy: string;
  total_return: number;
  sharpe_ratio: number;
  max_drawdown: number;
  parameters: Record<string, number | null>;
  last_updated: string;
  timeframe: string;
  bars_tested: number;
  data_start: string;
  data_end: string;
}

export type HistoricalParamsResponse = HistoricalParamsRow[];

async function fetchHistoricalParams(
  symbol: string,
  timeframe: string,
  signal?: AbortSignal,
): Promise<HistoricalParamsResponse> {
  const path = `/historical-params/${encodeURIComponent(symbol)}/${encodeURIComponent(timeframe)}`;
  const response = await authFetch(path, { signal });

  if (!response.ok) {
    const text = await response.text();
    logger.warn("[HistoricalParams] Request failed", {
      symbol,
      timeframe,
      status: response.status,
      body: text.slice(0, 500),
    });
    throw new Error(`Failed to load historical parameters: ${response.statusText}`);
  }

  const data: unknown = await response.json();
  if (!Array.isArray(data)) {
    logger.warn("[HistoricalParams] Unexpected response shape", { symbol, timeframe });
    throw new Error("Invalid historical parameters response");
  }

  return data;
}

export function useHistoricalParams(symbol: string, timeframe: string) {
  const enabled = Boolean(symbol?.trim() && timeframe?.trim());

  return useQuery({
    queryKey: ["historicalParams", symbol, timeframe],
    queryFn: ({ signal }) => fetchHistoricalParams(symbol, timeframe, signal),
    enabled,
    staleTime: 5 * 60 * 1000,
    retry: 2,
  });
}
