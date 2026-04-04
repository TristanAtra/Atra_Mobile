"""
src/routers/user_profile.py
User trading profile endpoints: GET and PUT /user/profile.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from config import settings
from src.models.user_profile import UserProfileRequest, UserProfileResponse

logger = logging.getLogger(__name__)

router = APIRouter()


def _init_supabase_client() -> Any | None:
    """Initialize the module-level Supabase client using service role key."""
    url = getattr(settings, "SUPABASE_URL", "") or ""
    key = getattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "") or ""
    if not url or not key:
        return None
    try:
        from supabase import create_client

        return create_client(url, key)
    except Exception as exc:
        logger.warning("Supabase client unavailable for user profile: %s", exc)
        return None


_supabase_client: Any | None = _init_supabase_client()

# Exposed for tests so they can patch without accessing the private helper.
_get_supabase_client = lambda: _supabase_client  # noqa: E731


@router.get("/user/profile", response_model=UserProfileResponse)
def get_user_profile(request: Request) -> UserProfileResponse:
    """Return the trading profile for the authenticated user. 404 if not found."""
    user_id: str = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    client = _supabase_client
    if client is None:
        raise HTTPException(status_code=503, detail="Profile service unavailable")

    try:
        result = client.table("user_trading_profile").select("*").eq("user_id", user_id).execute()
    except Exception as exc:
        logger.exception("Failed to fetch user profile for %s: %s", user_id, exc)
        raise HTTPException(status_code=500, detail="Failed to fetch profile") from exc

    if not result.data:
        raise HTTPException(status_code=404, detail="Profile not found")

    row = result.data[0]
    return UserProfileResponse(
        user_id=row["user_id"],
        experience_level=row.get("experience_level"),
        trading_style=row.get("trading_style"),
        risk_tolerance=row.get("risk_tolerance"),
        preferred_markets=row.get("preferred_markets"),
        watchlist_symbols=row.get("watchlist_symbols"),
        communication_tone=row.get("communication_tone"),
    )


@router.put("/user/profile", response_model=UserProfileResponse)
def put_user_profile(request: Request, body: UserProfileRequest) -> UserProfileResponse:
    """Upsert the trading profile for the authenticated user."""
    user_id: str = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    client = _supabase_client
    if client is None:
        raise HTTPException(status_code=503, detail="Profile service unavailable")

    upsert_data: dict = {"user_id": user_id}
    if body.experience_level is not None:
        upsert_data["experience_level"] = body.experience_level
    if body.trading_style is not None:
        upsert_data["trading_style"] = body.trading_style
    if body.risk_tolerance is not None:
        upsert_data["risk_tolerance"] = body.risk_tolerance
    if body.preferred_markets is not None:
        upsert_data["preferred_markets"] = body.preferred_markets
    if body.watchlist_symbols is not None:
        upsert_data["watchlist_symbols"] = body.watchlist_symbols
    if body.communication_tone is not None:
        upsert_data["communication_tone"] = body.communication_tone

    try:
        result = client.table("user_trading_profile").upsert(upsert_data, on_conflict="user_id").execute()
    except Exception as exc:
        logger.exception("Failed to upsert user profile for %s: %s", user_id, exc)
        raise HTTPException(status_code=500, detail="Failed to save profile") from exc

    if not result.data:
        raise HTTPException(status_code=500, detail="Profile save returned no data")

    row = result.data[0]
    logger.info("User profile upserted for user_id=%s", user_id)
    return UserProfileResponse(
        user_id=row["user_id"],
        experience_level=row.get("experience_level"),
        trading_style=row.get("trading_style"),
        risk_tolerance=row.get("risk_tolerance"),
        preferred_markets=row.get("preferred_markets"),
        watchlist_symbols=row.get("watchlist_symbols"),
        communication_tone=row.get("communication_tone"),
    )
