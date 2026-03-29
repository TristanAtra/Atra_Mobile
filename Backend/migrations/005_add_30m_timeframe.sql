-- Migration 005: Add '30m' to the ohlcv_timeframe_check constraint.
-- The Python code (data_provider.py, historical_store_supabase.py) treats 30m
-- as a valid canonical timeframe, but the original constraint omitted it, causing
-- every 30-minute bar upsert to be rejected by the DB.
--
-- Run this against existing databases that were created with migration 001.
-- New databases should use the updated 001_ohlcv_bars.sql which already includes '30m'.

ALTER TABLE ohlcv_bars
  DROP CONSTRAINT IF EXISTS ohlcv_timeframe_check;

ALTER TABLE ohlcv_bars
  ADD CONSTRAINT ohlcv_timeframe_check CHECK (timeframe IN (
    '1m', '5m', '15m', '30m', '1h', '4h', '1d', '1w'
  ));
