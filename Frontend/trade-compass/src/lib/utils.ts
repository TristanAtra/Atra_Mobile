import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import type { Candle } from "@/types/trading";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

const OHLC_KEYS = ["open", "high", "low", "close"] as const;

function isValidPrice(value: unknown): value is number {
  return value != null && typeof value === "number" && Number.isFinite(value);
}

/** Treat 0 as invalid for OHLC so bars with zero low/high/open/close get mean of neighbors. */
function isValidOhlcValue(value: unknown): value is number {
  return isValidPrice(value) && value !== 0;
}

/**
 * Replaces null/undefined/NaN/0 in open, high, low, close with the mean of the previous and next bar.
 * First bar: use next bar only; last bar: use previous only; single bar: leave as-is.
 * Fills left-to-right so consecutive null bars use already-filled neighbors.
 */
export function fillNullOhlcWithNeighborMean(candles: Candle[]): Candle[] {
  if (candles.length === 0 || candles.length === 1) return candles;
  const out = candles.map((c) => ({ ...c }));
  const n = out.length;
  for (const key of OHLC_KEYS) {
    for (let i = 0; i < n; i++) {
      const val = out[i][key];
      if (isValidOhlcValue(val)) continue;
      const prev = i > 0 ? out[i - 1][key] : undefined;
      const next = i < n - 1 ? out[i + 1][key] : undefined;
      const prevOk = isValidOhlcValue(prev);
      const nextOk = isValidOhlcValue(next);
      if (prevOk && nextOk) {
        out[i][key] = (prev! + next!) / 2;
      } else if (prevOk) {
        out[i][key] = prev!;
      } else if (nextOk) {
        out[i][key] = next!;
      }
    }
  }
  return out;
}

/**
 * Determines the appropriate number of decimal places for price display
 * by analyzing actual price movements in the data.
 *
 * For forex pairs:
 * - Minimum 3 decimals (all forex pairs need at least pipettes)
 * - More decimals if price movements are smaller (e.g., JPYGBP needs 6)
 *
 * @param candles - Array of candle data to analyze
 * @param samplePrice - Optional single price value if candles aren't available
 * @param assetClass - Optional asset class hint ('forex', 'stock', 'crypto')
 * @returns Number of decimal places needed (3-6 for forex, 2 for others)
 */
export function getPriceDecimals(
  candles?: Candle[],
  samplePrice?: number,
  assetClass?: "forex" | "stock" | "crypto",
): number {
  // For stocks/crypto, use 2 decimals
  if (assetClass === "stock" || assetClass === "crypto") {
    return 2;
  }

  // For forex, analyze price movements
  // Check if this is forex: explicit assetClass OR candles exist (likely forex if 6-char symbol)
  const isForex =
    assetClass === "forex" ||
    (candles && candles.length > 0 && assetClass !== "stock" && assetClass !== "crypto");

  if (isForex) {
    let priceToAnalyze = samplePrice;

    // First, get a sample price to analyze magnitude - prioritize samplePrice if provided
    if (candles && candles.length > 0) {
      // Get all price values (open, high, low, close) and find a valid non-zero price
      const allPrices = candles
        .flatMap((c) => [c.open, c.high, c.low, c.close])
        .filter((p) => p > 0 && Number.isFinite(p));
      // Use first valid price from candles, or fall back to samplePrice
      if (allPrices.length > 0) {
        priceToAnalyze = allPrices[0];
      } else if (priceToAnalyze === undefined) {
        priceToAnalyze = samplePrice;
      }
    }

    // CRITICAL: For very small prices, ALWAYS check price magnitude FIRST (before any movement analysis)
    // This ensures JPYGBP (~0.005) gets 6 decimals regardless of movement size or other factors
    if (priceToAnalyze !== undefined && priceToAnalyze > 0 && Number.isFinite(priceToAnalyze)) {
      if (priceToAnalyze < 0.01) {
        return 6; // Very small prices (e.g., JPYGBP ~0.005) - ALWAYS 6 decimals
      }
      if (priceToAnalyze < 0.1) {
        return 5; // Small prices - ALWAYS 5 decimals
      }
    }

    // For larger prices (>= 0.1), analyze actual price movements if candles available
    if (candles && candles.length > 0) {
      // Calculate minimum price difference (excluding zeros)
      const priceDiffs: number[] = [];
      for (let i = 0; i < candles.length - 1; i++) {
        const diff = Math.abs(candles[i].close - candles[i + 1].close);
        if (diff > 0 && Number.isFinite(diff)) {
          priceDiffs.push(diff);
        }
      }

      if (priceDiffs.length > 0) {
        const minDiff = Math.min(...priceDiffs);
        // Determine decimals needed based on minimum movement
        if (minDiff < 0.000001) return 6; // Very small movements
        if (minDiff < 0.00001) return 5; // Small movements
        if (minDiff < 0.0001) return 4; // Medium-small movements
        if (minDiff < 0.001) return 3; // Standard pip movements
        // If minDiff >= 0.001, continue to price magnitude check below
      }
    }

    // Fallback: Use price magnitude to estimate (for prices >= 0.1)
    if (priceToAnalyze !== undefined && priceToAnalyze > 0 && Number.isFinite(priceToAnalyze)) {
      if (priceToAnalyze < 1) return 4; // Medium prices (0.1 to 1)
      if (priceToAnalyze < 10) return 3; // Larger prices (1 to 10, e.g., some forex pairs)
      return 3; // Default for forex: at least 3 decimals (prices >= 10, e.g., USDJPY ~150)
    }

    // Default for forex: at least 3 decimals
    return 3;
  }

  // Default for unknown types
  return 2;
}
