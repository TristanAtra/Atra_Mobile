"""
config/settings.py
Central configuration.
"""

import os
from pathlib import Path

# --- ENVIRONMENT ---
# Set ENV=production on Render to disable docs, enable strict checks, etc.
ENV = os.getenv("ENV", "development").strip().lower()

# --- PATHS ---
BASE_DIR = Path(__file__).resolve().parent.parent
# Single store for OHLCV: all market data read/write here (stale-first + bootstrap).
HISTORICAL_DATA_DIR = BASE_DIR / "historical_data"
# Legacy: unused for OHLCV after single-store refactor; kept for DataCacheManager if needed.
CACHE_DIR = BASE_DIR / "data_cache"

HISTORICAL_DATA_DIR.mkdir(exist_ok=True)
CACHE_DIR.mkdir(exist_ok=True)

# --- CACHE CONFIGURATION ---
# Used by indicator result cache (api.py). Not used for OHLCV (single store: historical_data).
CACHE_TTL_MINUTES = 10  # Time-to-live for indicator cache (default 10 minutes)
# Legacy: only used by DataCacheManager (data_cache.py). OHLCV does not use it.
CACHE_ENABLED = True  # Toggle for DataCacheManager (set False to disable)
INDICATOR_CACHE_ENABLED = os.getenv("INDICATOR_CACHE_ENABLED", "true").lower() == "true"

# --- SUPABASE (JWT validation + analytics) ---
# Required for backend auth. From Supabase Dashboard: Project Settings -> API -> JWT Secret.
SUPABASE_JWT_SECRET = os.getenv("SUPABASE_JWT_SECRET", "").strip()
# Optional: expected JWT audience claim (e.g. "authenticated"). When set,
# tokens that do not carry this audience are rejected. Leave empty to skip
# audience verification (Supabase default behaviour).
SUPABASE_JWT_AUDIENCE = os.getenv("SUPABASE_JWT_AUDIENCE", "").strip()
# For API request logging to Supabase (service role). Set in .env.local or Render.
SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()

# --- API ANALYTICS (Supabase api_request_log) ---
API_ANALYTICS_ENABLED = os.getenv("API_ANALYTICS_ENABLED", "true").lower() == "true"
# Comma-separated paths to skip logging (e.g. health, docs). Empty = use default skip list.
_API_ANALYTICS_SKIP_RAW = os.getenv("API_ANALYTICS_SKIP_PATHS", "").strip()
API_ANALYTICS_SKIP_PATHS = (
    frozenset(s.strip() for s in _API_ANALYTICS_SKIP_RAW.split(",") if s.strip())
    if _API_ANALYTICS_SKIP_RAW
    else frozenset({"/health", "/ready", "/docs", "/redoc", "/openapi.json", "/"})
)

# --- CORS ---
# Comma-separated list of allowed frontend origins. On Render set to your Vercel URL (e.g. https://your-app.vercel.app).
# When unset, fallback below allows local dev (Vite default ports).
CORS_ORIGINS_RAW = os.getenv("CORS_ORIGINS", "").strip()
CORS_ORIGINS = [o.strip() for o in CORS_ORIGINS_RAW.split(",") if o.strip()]
if not CORS_ORIGINS:
    CORS_ORIGINS = [
        "http://localhost:5173",
        "http://localhost:8080",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:8080",
    ]  # local dev fallback

# --- RATE LIMIT (GLOBAL PER MINUTE) ---
RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true"
RATE_LIMIT_GLOBAL_PER_MINUTE = max(1, int(os.getenv("RATE_LIMIT_GLOBAL_PER_MINUTE", "500")))

# --- REDIS (OPTIONAL) ---
# Set default to false to avoid warnings when redis is not installed
REDIS_ENABLED = os.getenv("REDIS_ENABLED", "false").lower() == "true"
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
REDIS_KEY_PREFIX = os.getenv("REDIS_KEY_PREFIX", "atra")

# --- DATA PROVIDER (Polygon.io API) ---
# Get your API key from https://polygon.io/
# Local: set in Backend/.env.local or Backend/.env (loaded by api.py). Production: set POLYGON_API_KEY in Render.
POLYGON_API_KEY = os.getenv("POLYGON_API_KEY")

# --- AI ANALYST (LLM) ---
# Feature gate: set AI_ENABLED=true to activate /ai/analyze endpoint.
# When false the endpoint returns 503 — the rest of the platform is unaffected.
AI_ENABLED = os.getenv("AI_ENABLED", "false").lower() == "true"
# Standard model (OpenAI): env AI_STANDARD_MODEL — legacy alias AI_MODEL still read if unset.
_AI_STANDARD_RAW = os.getenv("AI_STANDARD_MODEL") or os.getenv("AI_MODEL") or ""
AI_STANDARD_MODEL = _AI_STANDARD_RAW.strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
# xAI Grok (OpenAI-compatible API) — used when /ai/agent requests reasoning mode.
# Accept either name; strip empty strings after coalesce.
_XAI_KEY_RAW = os.getenv("XAI_API_KEY") or os.getenv("GROK_API_KEY") or ""
XAI_API_KEY = _XAI_KEY_RAW.strip()
XAI_API_BASE = os.getenv("XAI_API_BASE", "https://api.x.ai/v1").strip().rstrip("/")
# Reasoning model: env AI_REASONING_MODEL — legacy alias GROK_REASONING_MODEL still read if unset.
_AI_REASONING_RAW = os.getenv("AI_REASONING_MODEL") or os.getenv("GROK_REASONING_MODEL") or ""
AI_REASONING_MODEL = _AI_REASONING_RAW.strip()
# Models that only accept the API default temperature (1); use 1.0 for these, 0.3 for others.
_MODELS_DEFAULT_TEMPERATURE_ONLY = frozenset({"gpt-5-mini"})
AI_TEMPERATURE = 1.0 if AI_STANDARD_MODEL in _MODELS_DEFAULT_TEMPERATURE_ONLY else 0.3
_REASONING_MODELS_DEFAULT_TEMP_ONLY = frozenset({"gpt-5-mini"})
AI_REASONING_TEMPERATURE = (
    1.0 if AI_REASONING_MODEL in _REASONING_MODELS_DEFAULT_TEMP_ONLY else 0.3
)
AI_PROMPT_VERSION = os.getenv("AI_PROMPT_VERSION", "v1").strip()
AI_LOG_RESPONSES = os.getenv("AI_LOG_RESPONSES", "false").lower() == "true"
# Agent tool-calling loop wall-clock cap (seconds). Reasoning models are often slower.
AI_AGENT_TIMEOUT_SECONDS = max(60, int(os.getenv("AI_AGENT_TIMEOUT_SECONDS", "180")))
AI_AGENT_REASONING_TIMEOUT_SECONDS = max(
    60, int(os.getenv("AI_AGENT_REASONING_TIMEOUT_SECONDS", "300"))
)

# --- NEWS (Polygon.io News API v2) ---
# Uses the same POLYGON_API_KEY — no additional key required.
NEWS_ENABLED = os.getenv("NEWS_ENABLED", "true").lower() == "true"
NEWS_MAX_ARTICLES: int = int(os.getenv("NEWS_MAX_ARTICLES", "5"))
NEWS_MAX_AGE_HOURS: int = int(os.getenv("NEWS_MAX_AGE_HOURS", "72"))

# --- MARKET DEFAULTS ---
DEFAULT_SYMBOL = "AAPL"
DEFAULT_TIMEFRAME = "1 hour"

# --- DATA COLLECTION (single store: historical_data/ or Supabase) ---
# Backend for persistent OHLCV: "file" (Parquet under historical_data/) or "supabase" (table ohlcv_bars).
HISTORICAL_STORE_BACKEND = os.getenv("HISTORICAL_STORE_BACKEND", "file").strip().lower()
if HISTORICAL_STORE_BACKEND not in ("file", "supabase"):
    HISTORICAL_STORE_BACKEND = "file"
DATA_LOOKBACK_DAYS = 60  # Fallback lookback when bootstrapping (days)
DEFAULT_ZOOM_DAYS = 7  # Default zoom period for charts (7 days = latest week)
HISTORICAL_LOOKBACK_DAYS = 365  # 1 year for persistent historical store (backfill / bootstrap)
HISTORICAL_STALE_FIRST_ENABLED = (
    os.getenv("HISTORICAL_STALE_FIRST_ENABLED", "true").lower() == "true"
)  # Serve from store first, refresh tail in background

# --- UI CONSTANTS ---
CHART_THEME = "plotly_dark"
CHART_HEIGHT = 750
NAVBAR_COLOR = "#1a1a1a"
BG_COLOR = "#121212"
