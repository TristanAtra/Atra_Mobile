"""
src/models/user_profile.py
Pydantic models for the user trading profile feature.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

ExperienceLevel = Literal["beginner", "intermediate", "advanced"]
TradingStyle = Literal["day_trading", "swing", "long_term", "mixed"]
RiskTolerance = Literal["low", "medium", "high"]
CommunicationTone = Literal["casual", "professional", "educational"]


class UserProfile(BaseModel):
    """User trading profile. All fields are optional to support partial saves."""

    experience_level: ExperienceLevel | None = None
    trading_style: TradingStyle | None = None
    risk_tolerance: RiskTolerance | None = None
    preferred_markets: list[str] | None = None
    watchlist_symbols: list[str] | None = None
    communication_tone: CommunicationTone | None = None


class UserProfileRequest(UserProfile):
    """Request body for PUT /user/profile — same shape as UserProfile."""


class UserProfileResponse(UserProfile):
    """Response body for GET and PUT /user/profile."""

    user_id: str
