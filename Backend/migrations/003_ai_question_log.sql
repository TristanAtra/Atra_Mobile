-- Migration 003: AI question logging and feedback
-- Tracks every AI interaction with optional thumbs up/down rating.

CREATE TABLE IF NOT EXISTS ai_question_log (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL,
  question text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  symbol text NOT NULL,
  timeframe text NOT NULL,
  market_context jsonb,
  endpoint text NOT NULL,
  thumbs_up boolean
);

CREATE INDEX IF NOT EXISTS idx_ai_question_log_user_id ON ai_question_log(user_id);
CREATE INDEX IF NOT EXISTS idx_ai_question_log_created_at ON ai_question_log(created_at);
