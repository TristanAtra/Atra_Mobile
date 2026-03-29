-- Phase 1: Historical OHLCV store in Supabase (replaces Parquet files).
-- Run once in Supabase Dashboard: SQL Editor, or via Supabase CLI.
-- Requires existing project (SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY).

-- Table: one row per bar (symbol + timeframe + timestamp).
CREATE TABLE IF NOT EXISTS ohlcv_bars (
  symbol   TEXT NOT NULL,
  timeframe TEXT NOT NULL,
  ts       TIMESTAMPTZ NOT NULL,
  open     DOUBLE PRECISION NOT NULL,
  high     DOUBLE PRECISION NOT NULL,
  low      DOUBLE PRECISION NOT NULL,
  close    DOUBLE PRECISION NOT NULL,
  volume   DOUBLE PRECISION NOT NULL,
  PRIMARY KEY (symbol, timeframe, ts),
  CONSTRAINT ohlcv_timeframe_check CHECK (timeframe IN (
    '1m', '5m', '15m', '30m', '1h', '4h', '1d', '1w'
  ))
);

-- Range and tail queries: filter by (symbol, timeframe) and ts.
CREATE INDEX IF NOT EXISTS idx_ohlcv_bars_symbol_timeframe_ts
  ON ohlcv_bars (symbol, timeframe, ts);

-- Optional: stats helper for monitoring (row count and distinct series count).
CREATE OR REPLACE FUNCTION get_ohlcv_stats()
RETURNS JSON
LANGUAGE sql
STABLE
AS $$
  SELECT json_build_object(
    'row_count', (SELECT count(*)::bigint FROM ohlcv_bars),
    'series_count', (SELECT count(*)::bigint FROM (
      SELECT 1 FROM ohlcv_bars GROUP BY symbol, timeframe
    ) t)
  );
$$;

COMMENT ON TABLE ohlcv_bars IS 'Persistent OHLCV bars (symbol, timeframe, ts). Replaces historical_data/*.parquet.';
