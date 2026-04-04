export type ExperienceLevel = "beginner" | "intermediate" | "advanced";
export type TradingStyle = "day_trading" | "swing" | "long_term" | "mixed";
export type RiskTolerance = "low" | "medium" | "high";
export type CommunicationTone = "casual" | "professional" | "educational";

export interface UserProfile {
  experience_level?: ExperienceLevel;
  trading_style?: TradingStyle;
  risk_tolerance?: RiskTolerance;
  preferred_markets?: string[];
  watchlist_symbols?: string[];
  communication_tone?: CommunicationTone;
}

export interface UserProfileResponse extends UserProfile {
  user_id: string;
}
