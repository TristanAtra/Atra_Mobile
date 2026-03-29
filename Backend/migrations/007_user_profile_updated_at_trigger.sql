-- Migration 007: Auto-update updated_at on user_trading_profile rows.
-- The original migration (004) set updated_at only on INSERT via DEFAULT now().
-- There was no trigger to refresh it on UPDATE, and the Python upsert code
-- did not set it explicitly — so updated_at never changed after the first save.
--
-- Run this against existing databases created with migration 004.
-- New databases should use the updated 004_user_trading_profile.sql which
-- already includes this trigger.

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_user_trading_profile_updated_at ON user_trading_profile;

CREATE TRIGGER trg_user_trading_profile_updated_at
  BEFORE UPDATE ON user_trading_profile
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();
