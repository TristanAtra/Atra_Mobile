"""
src/middleware/analytics.py
API request logging middleware — logs each request to Supabase api_request_log.
"""

import asyncio
import logging
import time
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware

from config import settings
from src.middleware.auth import _user_id_from_request

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Supabase client for analytics
# ---------------------------------------------------------------------------


def _init_supabase_client():
    """Initialize Supabase client for API analytics (api_request_log).
    Requires SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.
    """
    url = getattr(settings, "SUPABASE_URL", "") or ""
    key = getattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "") or ""
    if not url or not key:
        return None
    try:
        from supabase import create_client

        client = create_client(url, key)
        return client
    except Exception as exc:
        logger.warning("Supabase client not available for analytics: %s", exc)
        return None


_supabase_client = _init_supabase_client()

_url_set = bool(getattr(settings, "SUPABASE_URL", "") or "")
_key_set = bool(getattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "") or "")
logger.info(
    "API analytics Supabase: URL=%s SERVICE_ROLE_KEY=%s client=%s",
    "set" if _url_set else "MISSING",
    "set" if _key_set else "MISSING",
    "OK" if _supabase_client else "MISSING",
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _path_template(path: str) -> str | None:
    """Normalize path to a template for grouping
    (e.g. /market-data/AAPL/1hour -> /market-data/:symbol/:timeframe).
    """
    if not path or path == "/":
        return path or None
    parts = path.strip("/").split("/")
    if len(parts) >= 2 and parts[0] == "market-data":
        return "/market-data/:symbol/:timeframe"
    if len(parts) >= 4 and parts[0] == "indicators":
        return "/indicators/:type/:symbol/:timeframe"
    if len(parts) >= 4 and parts[0] == "levels" and parts[1] == "swing":
        if len(parts) >= 5 and parts[4] == "batch":
            return "/levels/swing/:symbol/:timeframe/batch"
        return "/levels/swing/:symbol/:timeframe"
    if len(parts) >= 3 and parts[0] == "backtest" and parts[1] == "result":
        return "/backtest/result/:job_id"
    if parts == ["cache", "stats"] or parts == ["backtest"]:
        return "/" + "/".join(parts)
    return None


def _insert_api_request_log(row: dict[str, Any]) -> None:
    """Sync insert one row into api_request_log. Called from thread so request is not blocked."""
    if not _supabase_client:
        return
    try:
        _supabase_client.table("api_request_log").insert(row).execute()
    except Exception as exc:
        logger.warning("API analytics insert failed: %s", exc)


# ---------------------------------------------------------------------------
# Analytics Middleware
# ---------------------------------------------------------------------------


class ApiAnalyticsMiddleware(BaseHTTPMiddleware):
    """Log each API request to Supabase api_request_log (fire-and-forget).
    Records method, path, status, timing, optional user_id.
    """

    async def dispatch(self, request, call_next):
        if not getattr(settings, "API_ANALYTICS_ENABLED", True):
            return await call_next(request)
        if request.url.path in getattr(settings, "API_ANALYTICS_SKIP_PATHS", frozenset()):
            return await call_next(request)
        if not _supabase_client:
            return await call_next(request)

        start = time.perf_counter()
        response = await call_next(request)
        response_time_ms = int((time.perf_counter() - start) * 1000)

        forwarded = (request.headers.get("x-forwarded-for") or "").strip()
        client_ip = (
            forwarded.split(",")[0].strip()
            if forwarded
            else (getattr(request.client, "host", None) if request.client else None)
        )
        user_agent = (request.headers.get("user-agent") or "")[:512]

        row = {
            "method": request.method,
            "path": request.url.path,
            "path_template": _path_template(request.url.path),
            "query_string": request.url.query or None,
            "status_code": response.status_code,
            "response_time_ms": response_time_ms,
            "user_id": _user_id_from_request(request),
            "client_ip": client_ip,
            "user_agent": user_agent or None,
        }

        try:
            asyncio.get_event_loop().run_in_executor(None, _insert_api_request_log, row)
        except Exception as exc:
            logger.warning("API analytics schedule failed: %s", exc)

        return response
