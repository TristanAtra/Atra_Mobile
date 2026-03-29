-- Migration: 004_user_trading_profile
-- User trading profile for personalizing AI responses.
--
-- Backend uses SUPABASE_SERVICE_ROLE_KEY which bypasses RLS.
-- If using anon key, add: ALTER TABLE user_trading_profile ENABLE ROW LEVEL SECURITY;
-- and create appropriate policies.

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

-- Trigger: keep updated_at current on every UPDATE.
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$;

CREATE TRIGGER trg_user_trading_profile_updated_at
  BEFORE UPDATE ON user_trading_profile
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();
