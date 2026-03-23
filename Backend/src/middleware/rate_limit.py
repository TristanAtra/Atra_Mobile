"""
src/middleware/rate_limit.py
Global rate limiting middleware — supports Redis or in-memory fallback.
"""

import logging
import threading
import time

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from config import settings

logger = logging.getLogger(__name__)

_RATE_LIMIT_SKIP_PATHS = frozenset({"/health", "/ready", "/docs", "/redoc", "/openapi.json", "/"})

# In-memory rate limit state (used when Redis is disabled)
_rate_limit_window_start: float = 0.0
_rate_limit_count: int = 0
_rate_limit_lock = threading.Lock()


class GlobalRateLimitMiddleware(BaseHTTPMiddleware):
    """Global rate limit: max RATE_LIMIT_GLOBAL_PER_MINUTE requests per minute (all users).
    Uses Redis when enabled, else in-memory.

    Pass redis_client via app.add_middleware(GlobalRateLimitMiddleware, redis_client=client).
    """

    def __init__(self, app, redis_client=None):
        super().__init__(app)
        self._redis_client = redis_client

    async def dispatch(self, request, call_next):
        if not settings.RATE_LIMIT_ENABLED:
            return await call_next(request)
        if request.url.path in _RATE_LIMIT_SKIP_PATHS:
            return await call_next(request)

        limit = settings.RATE_LIMIT_GLOBAL_PER_MINUTE
        exceeded = False
        retry_after = 60

        if self._redis_client and settings.REDIS_ENABLED:
            try:
                minute_ts = int(time.time() // 60)
                key = f"{settings.REDIS_KEY_PREFIX}:ratelimit:global:{minute_ts}"
                count = self._redis_client.incr(key)
                if count == 1:
                    self._redis_client.expire(key, 120)
                exceeded = count > limit
            except Exception as exc:
                logger.warning("Rate limit Redis check failed, blocking request (fail-closed): %s", exc)
                exceeded = True
        else:
            global _rate_limit_window_start, _rate_limit_count
            with _rate_limit_lock:
                now = time.time()
                if now - _rate_limit_window_start >= 60:
                    _rate_limit_window_start = now
                    _rate_limit_count = 0
                _rate_limit_count += 1
                exceeded = _rate_limit_count > limit

        if exceeded:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Try again later."},
                headers={"Retry-After": str(retry_after)},
            )
        return await call_next(request)
