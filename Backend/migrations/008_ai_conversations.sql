-- Migration 008: AI conversation persistence
-- Stores chat threads and individual messages for the AI analyst feature.
-- Enables conversation restore on refresh, history browsing, and model-switch
-- without losing context.
--
-- Backend uses SUPABASE_SERVICE_ROLE_KEY which bypasses RLS.
-- Depends on: 007 (set_updated_at trigger function).

-- ── Conversations ────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS ai_conversations (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     uuid NOT NULL,
  title       text NOT NULL DEFAULT 'New conversation',
  symbol      text,
  timeframe   text,
  model_mode  text NOT NULL DEFAULT 'standard'
                   CHECK (model_mode IN ('standard', 'reasoning')),
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_ai_conversations_user_id
  ON ai_conversations(user_id);
CREATE INDEX IF NOT EXISTS idx_ai_conversations_updated_at
  ON ai_conversations(updated_at DESC);

-- Reuse existing trigger function from migration 007
CREATE TRIGGER trg_ai_conversations_updated_at
  BEFORE UPDATE ON ai_conversations
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ── Messages ─────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS ai_messages (
  id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  conversation_id   uuid NOT NULL REFERENCES ai_conversations(id) ON DELETE CASCADE,
  sequence          integer NOT NULL,
  role              text NOT NULL CHECK (role IN ('user', 'assistant')),
  content           text NOT NULL DEFAULT '',
  message_type      text NOT NULL DEFAULT 'chat'
                         CHECK (message_type IN ('chat', 'full_analysis')),
  tool_calls        jsonb,
  backtest_results  jsonb,
  iterations        integer,
  log_id            uuid,
  created_at        timestamptz NOT NULL DEFAULT now(),

  UNIQUE(conversation_id, sequence)
);

CREATE INDEX IF NOT EXISTS idx_ai_messages_conversation_id
  ON ai_messages(conversation_id);
