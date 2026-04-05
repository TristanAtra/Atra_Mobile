"""
src/routers/feature_interest.py
Feature interest endpoints: users express interest in upcoming features.

POST /user/feature-interest   — upsert interest (authenticated)
GET  /user/feature-interest   — list user's interests (authenticated)
GET  /features/interest-counts — aggregate counts per feature (public)
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from config import settings
from src.models.feature_interest import (
    FeatureInterestCounts,
    FeatureInterestItem,
    FeatureInterestRequest,
    FeatureInterestResponse,
)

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
        logger.warning("Supabase client unavailable for feature interest: %s", exc)
        return None


_supabase_client: Any | None = _init_supabase_client()

# Exposed for tests so they can patch without accessing the private helper.
_get_supabase_client = lambda: _supabase_client  # noqa: E731


@router.post("/user/feature-interest", status_code=201)
def post_feature_interest(request: Request, body: FeatureInterestRequest) -> dict[str, str]:
    """Record user interest in an upcoming feature. Idempotent via upsert."""
    user_id: str | None = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    client = _supabase_client
    if client is None:
        raise HTTPException(status_code=503, detail="Feature interest service unavailable")

    try:
        client.table("feature_interest").upsert(
            {"user_id": user_id, "feature_key": body.feature_key},
            on_conflict="user_id,feature_key",
        ).execute()
    except Exception as exc:
        logger.exception("Failed to upsert feature interest for user=%s feature=%s: %s", user_id, body.feature_key, exc)
        raise HTTPException(status_code=500, detail="Failed to save feature interest") from exc

    logger.info("Feature interest recorded: user_id=%s feature_key=%s", user_id, body.feature_key)
    return {"status": "ok"}


@router.get("/user/feature-interest", response_model=FeatureInterestResponse)
def get_feature_interests(request: Request) -> FeatureInterestResponse:
    """Return all feature interests for the authenticated user."""
    user_id: str | None = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    client = _supabase_client
    if client is None:
        raise HTTPException(status_code=503, detail="Feature interest service unavailable")

    try:
        result = (
            client.table("feature_interest")
            .select("feature_key, created_at")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .execute()
        )
    except Exception as exc:
        logger.exception("Failed to fetch feature interests for user=%s: %s", user_id, exc)
        raise HTTPException(status_code=500, detail="Failed to fetch feature interests") from exc

    items = [FeatureInterestItem(feature_key=row["feature_key"], created_at=row["created_at"]) for row in result.data]
    return FeatureInterestResponse(interests=items)


@router.get("/features/interest-counts", response_model=FeatureInterestCounts)
def get_feature_interest_counts() -> FeatureInterestCounts:
    """Return aggregate interest counts per feature_key. Public endpoint (no auth)."""
    client = _supabase_client
    if client is None:
        raise HTTPException(status_code=503, detail="Feature interest service unavailable")

    try:
        # Supabase PostgREST doesn't support GROUP BY directly.
        # Fetch all feature_keys and aggregate in Python.
        result = client.table("feature_interest").select("feature_key").execute()
    except Exception as exc:
        logger.exception("Failed to fetch feature interest counts: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to fetch interest counts") from exc

    counts: dict[str, int] = {}
    for row in result.data:
        key = row["feature_key"]
        counts[key] = counts.get(key, 0) + 1

    return FeatureInterestCounts(counts=counts)
