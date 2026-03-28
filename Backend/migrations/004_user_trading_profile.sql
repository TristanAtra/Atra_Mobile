-- Migration: 003_user_trading_profile
-- User trading profile for personalizing AI responses.
-- NOTE: If Phase 2 (question logging) also uses 003, rename one to 004 at merge time.

CREATE TABLE user_trading_profile (
  user_id uuid PRIMARY KEY,
  experience_level text CHECK (experience_level IN ('beginner', 'intermediate', 'advanced')),
  trading_style text CHECK (trading_style IN ('day_trading', 'swing', 'long_term', 'mixed')),
  risk_tolerance text CHECK (risk_tolerance IN ('low', 'medium', 'high')),
  preferred_markets text[],
  communication_tone text CHECK (communication_tone IN ('casual', 'professional', 'educational')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
