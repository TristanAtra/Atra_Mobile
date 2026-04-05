"""
src/middleware/auth.py
JWT validation and authentication middleware for Supabase tokens.
"""

import logging
from typing import Any

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# JWKS client (asymmetric token verification)
# ---------------------------------------------------------------------------


def _init_jwks_client():
    """Initialize PyJWT JWKS client for ES256 token verification.

    Fetches the public key set from Supabase's OIDC endpoint so we can
    verify ES256-signed JWTs locally without a network call per request.
    The PyJWKClient caches keys internally and refreshes them when a
    key-id (kid) is not found.
    """
    supabase_url = (getattr(settings, "SUPABASE_URL", "") or "").rstrip("/")
    if not supabase_url:
        logger.warning("SUPABASE_URL not set - JWKS client disabled; ES256 tokens cannot be verified")
        return None
    try:
        from jwt import PyJWKClient

        jwks_url = f"{supabase_url}/auth/v1/.well-known/jwks.json"
        client = PyJWKClient(jwks_url, cache_keys=True, lifespan=3600)
        logger.info("JWKS client ready: %s", jwks_url)
        return client
    except Exception as exc:
        logger.warning("JWKS client init failed: %s", exc)
        return None


_jwks_client = _init_jwks_client()


# ---------------------------------------------------------------------------
# JWT helpers
# ---------------------------------------------------------------------------


def _decode_jwt(token: str) -> dict[str, Any] | None:
    """Decode and verify a Supabase JWT.

    Supports both symmetric (HS256/384/512) and asymmetric (ES256)
    algorithms.  Returns the decoded payload dict on success, or None
    on any failure.
    """
    import jwt as pyjwt

    header = pyjwt.get_unverified_header(token)
    alg = header.get("alg", "HS256")

    decode_opts: dict[str, Any] = {"verify_exp": True}
    decode_kwargs: dict[str, Any] = {}

    jwt_audience = getattr(settings, "SUPABASE_JWT_AUDIENCE", "") or ""
    if jwt_audience:
        decode_opts["verify_aud"] = True
        decode_kwargs["audience"] = jwt_audience
    else:
        decode_opts["verify_aud"] = False

    if alg in {"HS256", "HS384", "HS512"}:
        if not settings.SUPABASE_JWT_SECRET:
            return None
        return pyjwt.decode(
            token,
            settings.SUPABASE_JWT_SECRET,
            algorithms=[alg],
            options=decode_opts,
            **decode_kwargs,
        )

    if alg in {"ES256", "ES384", "ES512", "RS256", "RS384", "RS512"}:
        if not _jwks_client:
            logger.warning("Cannot verify %s token: JWKS client not initialised", alg)
            return None
        signing_key = _jwks_client.get_signing_key_from_jwt(token)
        return pyjwt.decode(
            token,
            signing_key.key,
            algorithms=[alg],
            options=decode_opts,
            **decode_kwargs,
        )

    return None


def _user_id_from_request(request) -> str | None:
    """Extract user_id (uuid) from Authorization Bearer JWT if present and valid."""
    auth = request.headers.get("authorization") or ""
    if not auth.startswith("Bearer "):
        return None
    token = auth[7:].strip()
    if not token:
        return None
    try:
        payload = _decode_jwt(token)
        if payload:
            sub = payload.get("sub")
            if sub and isinstance(sub, str):
                return sub
    except (ValueError, KeyError, TypeError) as exc:
        logger.debug("Could not extract user_id from JWT: %s", exc)
    return None


# ---------------------------------------------------------------------------
# Auth Middleware
# ---------------------------------------------------------------------------

_AUTH_SKIP_PATHS = frozenset(
    {
        "/",
        "/health",
        "/ready",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/features/interest-counts",
    }
)


class AuthMiddleware(BaseHTTPMiddleware):
    """Reject every request that does not carry a valid Supabase JWT.

    • Skips health / docs paths and CORS preflight (OPTIONS).
    • Validates expiry (audience check intentionally omitted for Supabase compatibility).
    • On success, stores user_id and email on ``request.state`` so
      downstream handlers can access them.
    """

    async def dispatch(self, request, call_next):
        if request.url.path in _AUTH_SKIP_PATHS or request.method == "OPTIONS":
            return await call_next(request)

        auth = (request.headers.get("authorization") or "").strip()
        if not auth.startswith("Bearer "):
            logger.warning("Auth rejected: no Bearer token (path=%s)", request.url.path)
            return JSONResponse(
                status_code=401,
                content={"detail": "Missing authentication token"},
                headers={"WWW-Authenticate": "Bearer"},
            )

        token = auth[7:].strip()
        if not token:
            logger.warning("Auth rejected: empty token (path=%s)", request.url.path)
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid authentication token"},
                headers={"WWW-Authenticate": "Bearer"},
            )

        try:
            payload = _decode_jwt(token)
            if payload is None:
                logger.warning("Auth rejected: _decode_jwt returned None (path=%s)", request.url.path)
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Invalid authentication token"},
                    headers={"WWW-Authenticate": "Bearer"},
                )
            user_id = payload.get("sub")
            if not user_id or not isinstance(user_id, str):
                logger.warning("Auth rejected: JWT has no 'sub' claim (path=%s)", request.url.path)
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Invalid authentication token"},
                    headers={"WWW-Authenticate": "Bearer"},
                )
            request.state.user_id = user_id
            request.state.user_email = payload.get("email")
        except Exception as exc:
            import jwt as pyjwt

            if isinstance(exc, pyjwt.ExpiredSignatureError):
                detail = "Token expired. Please log in again."
            else:
                detail = "Invalid authentication token"
            logger.warning("Auth JWT error (path=%s): %s: %s", request.url.path, type(exc).__name__, exc)
            return JSONResponse(
                status_code=401,
                content={"detail": detail},
                headers={"WWW-Authenticate": "Bearer"},
            )

        return await call_next(request)
