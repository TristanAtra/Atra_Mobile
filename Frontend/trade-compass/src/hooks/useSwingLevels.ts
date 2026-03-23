import { useQuery, keepPreviousData } from "@tanstack/react-query";
import type { SwingLevel } from "@/types/trading";
import { authFetch } from "@/lib/authFetch";

async function fetchSwingLevels(
  symbol: string,
  timeframe: string,
  sensitivity?: number,
  fromTimestamp?: number,
  signal?: AbortSignal,
): Promise<SwingLevel[]> {
  const params = new URLSearchParams();
  if (sensitivity !== undefined) {
    params.set("sensitivity", sensitivity.toString());
  }
  if (fromTimestamp !== undefined) {
    params.set("from_timestamp", fromTimestamp.toString());
  }

  const queryString = params.toString() ? `?${params}` : "";

  const response = await authFetch(`/levels/swing/${symbol}/${timeframe}${queryString}`, {
    signal,
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch swing levels: ${response.statusText}`);
  }

  return response.json();
}

export function useSwingLevels(
  symbol: string,
  timeframe: string,
  sensitivity?: number,
  fromTimestamp?: number,
  enabled: boolean = true,
) {
  return useQuery({
    queryKey: ["swingLevels", symbol, timeframe, sensitivity, fromTimestamp],
    queryFn: ({ signal }) =>
      fetchSwingLevels(symbol, timeframe, sensitivity, fromTimestamp, signal),
    staleTime: 60000,
    enabled: enabled && !!symbol && !!timeframe,
    retry: 2,
    placeholderData: keepPreviousData,
  });
}

// Batch response: { "0.1": SwingLevel[], "0.5": SwingLevel[], "1": SwingLevel[] }
export type SwingLevelsBatchResult = Record<string, SwingLevel[]>;

async function fetchSwingLevelsBatch(
  symbol: string,
  timeframe: string,
  fromTimestamp?: number,
  signal?: AbortSignal,
): Promise<SwingLevelsBatchResult> {
  const params = new URLSearchParams();
  if (fromTimestamp !== undefined) {
    params.set("from_timestamp", fromTimestamp.toString());
  }
  const queryString = params.toString() ? `?${params}` : "";

  const response = await authFetch(`/levels/swing/${symbol}/${timeframe}/batch${queryString}`, {
    signal,
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch swing levels batch: ${response.statusText}`);
  }

  return response.json();
}

export function useSwingLevelsBatch(
  symbol: string,
  timeframe: string,
  fromTimestamp?: number,
  enabled: boolean = true,
) {
  return useQuery({
    queryKey: ["swingLevelsBatch", symbol, timeframe, fromTimestamp],
    queryFn: ({ signal }) => fetchSwingLevelsBatch(symbol, timeframe, fromTimestamp, signal),
    staleTime: 60000,
    enabled: enabled && !!symbol && !!timeframe,
    retry: 2,
    placeholderData: keepPreviousData,
  });
}
