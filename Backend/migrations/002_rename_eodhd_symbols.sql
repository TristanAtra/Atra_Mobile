-- Migration: Rename EODHD-format symbols to Polygon.io format in ohlcv_bars.
-- Run ONCE after deploying the Polygon.io data provider code.
-- Safe to skip if you prefer to re-backfill from scratch (old rows are harmless).
--
-- IMPORTANT: Run in a transaction. Preview with SELECT first, then UPDATE.
-- Run in Supabase Dashboard: SQL Editor.

BEGIN;

-- 1. Stocks: Remove .US suffix  (AAPL.US -> AAPL, GOOGL.US -> GOOGL, etc.)
--    Exclude share-class tickers (BRK-B.US handled separately below).
UPDATE ohlcv_bars
SET symbol = REPLACE(symbol, '.US', '')
WHERE symbol LIKE '%.US'
  AND symbol NOT LIKE '%-%';

-- 2. Share-class: BRK-B.US -> BRK.B, BRK-A.US -> BRK.A
--    Convert hyphen to dot and strip .US suffix.
UPDATE ohlcv_bars
SET symbol = REPLACE(REPLACE(symbol, '.US', ''), '-', '.')
WHERE symbol LIKE '%-_.US';

-- 3. Forex: USDJPY.FOREX -> C:USDJPY
UPDATE ohlcv_bars
SET symbol = 'C:' || REPLACE(symbol, '.FOREX', '')
WHERE symbol LIKE '%.FOREX';

-- 4. Crypto: BTC-USD.CC -> X:BTCUSD
UPDATE ohlcv_bars
SET symbol = 'X:' || REPLACE(REPLACE(symbol, '.CC', ''), '-', '')
WHERE symbol LIKE '%.CC';

COMMIT;

-- Verify: check for any remaining old-format symbols
-- SELECT DISTINCT symbol FROM ohlcv_bars WHERE symbol LIKE '%.US' OR symbol LIKE '%.FOREX' OR symbol LIKE '%.CC';
