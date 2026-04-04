-- Migration 009: Add watchlist symbols to user trading profile
-- Stores the user's starred symbols so backend AI features can reference them.

ALTER TABLE user_trading_profile
  ADD COLUMN IF NOT EXISTS watchlist_symbols text[] DEFAULT '{}';
