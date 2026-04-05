-- Migration 010: Feature interest tracking
-- Stores user interest in upcoming features (paper trading, price alerts, etc.)
-- Depends on: Supabase auth.users

CREATE TABLE IF NOT EXISTS feature_interest (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     UUID NOT NULL,
  feature_key TEXT NOT NULL,
  created_at  TIMESTAMPTZ DEFAULT now(),
  UNIQUE(user_id, feature_key)
);

CREATE INDEX IF NOT EXISTS idx_feature_interest_user ON feature_interest(user_id);
CREATE INDEX IF NOT EXISTS idx_feature_interest_feature ON feature_interest(feature_key);

ALTER TABLE feature_interest ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can insert own interest"
  ON feature_interest FOR INSERT
  WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can read own interest"
  ON feature_interest FOR SELECT
  USING (auth.uid() = user_id);
