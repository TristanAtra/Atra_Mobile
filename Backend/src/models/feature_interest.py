"""
src/models/feature_interest.py
Pydantic models for the feature interest tracking system.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class FeatureInterestRequest(BaseModel):
    """Request body for POST /user/feature-interest."""

    feature_key: str = Field(..., min_length=1, max_length=100)


class FeatureInterestItem(BaseModel):
    """A single feature interest record."""

    feature_key: str
    created_at: str


class FeatureInterestResponse(BaseModel):
    """Response body for GET /user/feature-interest."""

    interests: list[FeatureInterestItem]


class FeatureInterestCounts(BaseModel):
    """Response body for GET /features/interest-counts."""

    counts: dict[str, int]
