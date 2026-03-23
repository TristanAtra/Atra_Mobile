import { useMutation } from "@tanstack/react-query";
import type { BacktestParams, BacktestResult, MultiIndicatorBacktestParams } from "@/types/trading";
import { authFetch } from "@/lib/authFetch";
import { logger } from "@/lib/logger";

async function runBacktest(params: BacktestParams): Promise<BacktestResult> {
  logger.log("=== BACKTEST REQUEST ===");
  logger.log("Strategy:", params.strategy);
  logger.log("Params:", JSON.stringify(params, null, 2));

  const response = await authFetch(`/backtest`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(params),
  });

  logger.log("Response status:", response.status);

  if (!response.ok) {
    const errorText = await response.text();
    console.error("Backtest error:", errorText);
    throw new Error(`Backtest failed: ${response.statusText}`);
  }

  const result = await response.json();
  logger.log("=== BACKTEST RESULT ===");
  logger.log("Trades count:", result.trades?.length ?? 0);
  logger.log("Result:", result);

  return result;
}

async function runMultiIndicatorBacktest(
  params: MultiIndicatorBacktestParams,
): Promise<BacktestResult> {
  logger.log("=== MULTI-INDICATOR BACKTEST REQUEST ===");
  logger.log(
    "Indicators:",
    params.indicators.map((i) => i.type),
  );
  logger.log("Entry Rules - Long:", params.entry_rules.long);
  logger.log("Entry Rules - Short:", params.entry_rules.short);
  logger.log("Full Params:", JSON.stringify(params, null, 2));

  const response = await authFetch(`/backtest`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(params),
  });

  logger.log("Response status:", response.status);

  if (!response.ok) {
    const errorText = await response.text();
    console.error("Multi-indicator backtest error:", errorText);
    throw new Error(`Backtest failed: ${response.statusText}`);
  }

  const result = await response.json();
  logger.log("=== MULTI-INDICATOR BACKTEST RESULT ===");
  logger.log("Trades count:", result.trades?.length ?? 0);
  logger.log("Total Return:", result.total_return);
  logger.log("Win Rate:", result.win_rate);

  return result;
}

export function useBacktest() {
  return useMutation({
    mutationFn: runBacktest,
  });
}

export function useMultiIndicatorBacktest() {
  return useMutation({
    mutationFn: runMultiIndicatorBacktest,
    onError: (error) => {
      console.error("Multi-indicator backtest mutation error:", error);
    },
  });
}
