# Database migrations

Run SQL migrations once in your Supabase project (development and production use the same schema).

## 001_ohlcv_bars.sql

Creates the `ohlcv_bars` table and optional `get_ohlcv_stats()` RPC for the historical OHLCV store (Phase 1).

**How to run:**

1. Open [Supabase Dashboard](https://supabase.com/dashboard) → your project → **SQL Editor**.
2. Paste the contents of `001_ohlcv_bars.sql`.
3. Click **Run**.

Or with Supabase CLI: `supabase db push` (if you manage migrations via CLI).

---

## Phase 2: Using the store (file vs Supabase)

The backend uses a **store abstraction** for all OHLCV persistence. The store is chosen by env:

- **`HISTORICAL_STORE_BACKEND=file`** (default): Parquet files under `historical_data/` (same as before).
- **`HISTORICAL_STORE_BACKEND=supabase`**: Table `ohlcv_bars` in Supabase (run `001_ohlcv_bars.sql` first).

**How it works:**

1. **DataProvider** calls the store for every read/write: `read()`, `read_range()`, `read_tail()`, `upsert_bars()`, `delete()`, `stats()`.
2. When a user requests a symbol/timeframe, the app reads from the store first. If missing, it fetches from the Polygon.io API and writes the result to the store (file or Supabase).
3. Background tail refresh loads from the store, fetches new bars from Polygon.io, merges, and writes back to the store.

**How to test:**

1. **File store (default)**
   - Do not set `HISTORICAL_STORE_BACKEND` or set it to `file`.
   - Run the backend, request market data for a symbol (e.g. `GET /market-data/AAPL/1h`).
   - Check that `Backend/historical_data/` gets `AAPL.US/1h.parquet` (or similar).
   - `GET /cache/stats` should show `"store": "historical_data"` and non-zero counts after requests.

2. **Supabase store**
   - Run `001_ohlcv_bars.sql` in your Supabase project.
   - Set `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` in `.env.local` (or Render).
   - Set `HISTORICAL_STORE_BACKEND=supabase`.
   - Restart the backend. Request market data for a symbol.
   - In Supabase: Table Editor → `ohlcv_bars` should have rows for that symbol/timeframe.
   - `GET /cache/stats` should show `"store": "supabase"` and `row_count` / `series_count` from the RPC.

---

## Phase 3: Backfill and optional Parquet migration

**Backfill script** (`scripts/backfill_historical.py`) now writes to the **configured store** (file or Supabase), not only to Parquet.

- With `HISTORICAL_STORE_BACKEND=file`: backfill populates `historical_data/*.parquet`.
- With `HISTORICAL_STORE_BACKEND=supabase`: backfill populates the `ohlcv_bars` table in Supabase.

Run from the Backend directory (ensure `.env.local` has `POLYGON_API_KEY` and, for Supabase, `HISTORICAL_STORE_BACKEND=supabase` and Supabase keys):

```bash
python scripts/backfill_historical.py
```

**Optional: migrate existing Parquet to Supabase** (`scripts/migrate_parquet_to_supabase.py`)

If you have data in `historical_data/*.parquet` and want to copy it into Supabase without re-fetching from the API, run once:

```bash
# Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY, then:
python scripts/migrate_parquet_to_supabase.py
```

This reads each `historical_data/{symbol}/{timeframe}.parquet` and upserts into `ohlcv_bars`. Idempotent (safe to run multiple times).
