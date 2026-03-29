-- Migration 006: API request logging table.
-- Required by src/middleware/analytics.py which inserts one row per request.
-- No migration for this table existed previously, causing all inserts to fail
-- with a "relation does not exist" error.
--
-- Backend uses SUPABASE_SERVICE_ROLE_KEY which bypasses RLS.
-- If using anon key, add: ALTER TABLE api_request_log ENABLE ROW LEVEL SECURITY;
-- and create appropriate policies.

CREATE TABLE IF NOT EXISTS api_request_log (
  id              uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at      timestamptz NOT NULL DEFAULT now(),
  method          text        NOT NULL,
  path            text        NOT NULL,
  path_template   text,
  query_string    text,
  status_code     integer     NOT NULL,
  response_time_ms integer    NOT NULL,
  user_id         uuid,
  client_ip       text,
  user_agent      text
);

CREATE INDEX IF NOT EXISTS idx_api_request_log_user_id
  ON api_request_log (user_id);

CREATE INDEX IF NOT EXISTS idx_api_request_log_created_at
  ON api_request_log (created_at);

COMMENT ON TABLE api_request_log IS 'One row per API request. Populated by ApiAnalyticsMiddleware via service role key.';
