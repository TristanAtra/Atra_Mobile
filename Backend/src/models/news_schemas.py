"""
src/models/news_schemas.py
Pydantic models for the Polygon.io News API v2 integration.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class NewsArticle(BaseModel):
    """A single financial news article from Polygon.io."""

    title: str
    description: str = ""
    published_utc: str
    source: str
    url: str
    sentiment: str | None = None
    sentiment_reasoning: str | None = None
    tickers: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
