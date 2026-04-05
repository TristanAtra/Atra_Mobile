"""
api.py
The Full Backend for your SaaS.
Handles Data, Indicators, Backtesting, Asset Logic, and Intrabar Simulation.
"""

from pathlib import Path

# Load .env.local and .env from Backend directory before any config imports
_backend_dir = Path(__file__).resolve().parent
try:
    from dotenv import load_dotenv

    load_dotenv(_backend_dir / ".env.local")
    load_dotenv(_backend_dir / ".env")
except ImportError:
    pass  # python-dotenv not installed; rely on system env only (e.g. Render)

import logging
import os

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.gzip import GZipMiddleware

from config import settings

# --- Import Core Modules ---
from src.core.dependencies import redis_client

# --- Import Middleware ---
from src.middleware.analytics import ApiAnalyticsMiddleware
from src.middleware.auth import AuthMiddleware
from src.middleware.rate_limit import GlobalRateLimitMiddleware
from src.middleware.security import SecurityHeadersMiddleware

# --- Import Routers ---
from src.routers.ai import router as ai_router
from src.routers.ai_conversations import router as ai_conversations_router
from src.routers.backtest import router as backtest_router
from src.routers.feature_interest import router as feature_interest_router
from src.routers.health import router as health_router
from src.routers.historical_params import router as historical_params_router
from src.routers.indicators import router as indicators_router
from src.routers.levels import router as levels_router
from src.routers.market_data import router as market_data_router
from src.routers.user_profile import router as user_profile_router

logger = logging.getLogger(__name__)

# --- Sentry Error Monitoring ---
# Sends unhandled exceptions and performance traces to Sentry.
# No-op if SENTRY_DSN is not set.
_sentry_dsn = os.getenv("SENTRY_DSN", "").strip()
if _sentry_dsn:
    try:
        import sentry_sdk

        sentry_sdk.init(
            dsn=_sentry_dsn,
            environment=settings.ENV,
            # Capture 100% of errors, sample 20% of performance traces
            traces_sample_rate=0.2,
            send_default_pii=False,
        )
        logger.info("Sentry initialised (env=%s)", settings.ENV)
    except Exception as exc:
        logger.warning("Sentry init failed: %s", exc)

_is_production = settings.ENV == "production"

app = FastAPI(
    title="ATRA API",
    docs_url=None if _is_production else "/docs",
    redoc_url=None if _is_production else "/redoc",
    openapi_url=None if _is_production else "/openapi.json",
)

# --- Startup Validation ---
# Crash early with a clear message if required env vars are missing.
# This prevents the app from starting and silently failing at runtime.


@app.on_event("startup")
def _validate_config():
    missing = []
    if not settings.POLYGON_API_KEY:
        missing.append("POLYGON_API_KEY")
    if not settings.SUPABASE_URL:
        missing.append("SUPABASE_URL")
    if missing:
        raise RuntimeError(
            f"Missing required environment variables: {', '.join(missing)}. "
            f"Set them in Backend/.env.local (local) or in Render environment (production)."
        )

    if settings.HISTORICAL_STORE_BACKEND == "supabase":
        if not settings.SUPABASE_SERVICE_ROLE_KEY:
            raise RuntimeError(
                "SUPABASE_SERVICE_ROLE_KEY is required when HISTORICAL_STORE_BACKEND=supabase. "
                "Set it in Backend/.env.local (local) or in Render environment (production)."
            )
    elif not settings.SUPABASE_SERVICE_ROLE_KEY:
        logger.warning(
            "SUPABASE_SERVICE_ROLE_KEY is not set — API analytics, AI question logging, "
            "and user profile storage will be unavailable."
        )

    logger.info(
        "Config OK: ENV=%s, POLYGON_API_KEY=set, SUPABASE_URL=set, "
        "HISTORICAL_STORE_BACKEND=%s, SERVICE_ROLE_KEY=%s, JWT_SECRET=%s",
        settings.ENV,
        settings.HISTORICAL_STORE_BACKEND,
        "set" if settings.SUPABASE_SERVICE_ROLE_KEY else "not set",
        "set" if settings.SUPABASE_JWT_SECRET else "not set (using JWKS)",
    )


app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(GZipMiddleware, minimum_size=500)
# Auth gate must be registered BEFORE CORSMiddleware so that CORS wraps it.
# Starlette executes middleware from last-registered (outermost) to first-registered (innermost).
# Result: Analytics → RateLimit → CORS → Auth → GZip → SecurityHeaders → routes
# This ensures 401 responses also carry CORS headers and security headers.
app.add_middleware(AuthMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GlobalRateLimitMiddleware, redis_client=redis_client)
app.add_middleware(ApiAnalyticsMiddleware)
logger.info("CORS allow_origins: %s", settings.CORS_ORIGINS)


# --- EXCEPTION HANDLERS ---
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc):
    logger.warning("422 Validation error on %s %s: %s", request.method, request.url.path, exc.errors())
    return JSONResponse(status_code=422, content={"detail": "Invalid request parameters"})


# --- ROUTERS ---
app.include_router(health_router)
app.include_router(historical_params_router)
app.include_router(market_data_router)
app.include_router(indicators_router)
app.include_router(levels_router)
app.include_router(backtest_router)
app.include_router(ai_router)
app.include_router(ai_conversations_router)
app.include_router(user_profile_router)
app.include_router(feature_interest_router)
