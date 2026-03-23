import { MultiIndicatorType } from "./trading";

export type IndicatorCategory =
  | "favorites"
  | "trend"
  | "oscillators"
  | "volatility"
  | "support_resistance";

export interface IndicatorDefinition {
  id: string;
  type: MultiIndicatorType;
  name: string;
  description: string;
  category: IndicatorCategory;
  isNew?: boolean;
  isBeta?: boolean;
}

export const INDICATOR_CATEGORIES: Record<IndicatorCategory, { label: string; iconName: string }> =
  {
    favorites: { label: "Favorites", iconName: "Star" },
    trend: { label: "Trend", iconName: "TrendingUp" },
    oscillators: { label: "Oscillators", iconName: "Activity" },
    volatility: { label: "Volatility", iconName: "Layers" },
    support_resistance: { label: "Support & Resistance", iconName: "GitBranch" },
  };

export const ALL_INDICATORS: IndicatorDefinition[] = [
  // Trend indicators
  {
    id: "ema",
    type: "ema",
    name: "Exponential Moving Average (EMA)",
    description: "Weights recent prices more heavily",
    category: "trend",
  },
  {
    id: "sma",
    type: "ma",
    name: "Simple Moving Average (SMA)",
    description: "Smooths price data over a period",
    category: "trend",
  },

  // Volatility
  {
    id: "atr",
    type: "atr",
    name: "Average True Range (ATR)",
    description: "Volatility / stop-size measure",
    category: "volatility",
  },
  {
    id: "donchian",
    type: "donchian",
    name: "Donchian Channels",
    description: "High/Low breakout ranges (Turtle Trading)",
    category: "volatility",
  },

  // Oscillators
  {
    id: "rsi",
    type: "rsi",
    name: "Relative Strength Index (RSI)",
    description: "Momentum oscillator measuring speed of price changes",
    category: "oscillators",
  },
  {
    id: "macd",
    type: "macd",
    name: "MACD",
    description: "Trend-following momentum indicator",
    category: "oscillators",
  },
  {
    id: "williams",
    type: "williams",
    name: "Williams %R",
    description: "Momentum oscillator for overbought/oversold levels",
    category: "oscillators",
  },
  {
    id: "obv",
    type: "obv",
    name: "On-Balance Volume (OBV)",
    description: "Cumulative volume indicator for trend confirmation",
    category: "oscillators",
  },

  // Volatility
  {
    id: "bollinger",
    type: "boll",
    name: "Bollinger Bands",
    description: "Volatility bands placed above and below moving average",
    category: "volatility",
  },

  // Support & Resistance
  {
    id: "sr",
    type: "sr",
    name: "Support & Resistance",
    description: "Automatically detected key price levels",
    category: "support_resistance",
  },
];

// Helper to get indicators by category
export function getIndicatorsByCategory(
  category: IndicatorCategory | "all",
): IndicatorDefinition[] {
  if (category === "all") {
    return ALL_INDICATORS;
  }
  return ALL_INDICATORS.filter((ind) => ind.category === category);
}

// Helper to search indicators
export function searchIndicators(query: string): IndicatorDefinition[] {
  const lowerQuery = query.toLowerCase();
  return ALL_INDICATORS.filter(
    (ind) =>
      ind.name.toLowerCase().includes(lowerQuery) ||
      ind.description.toLowerCase().includes(lowerQuery),
  );
}
