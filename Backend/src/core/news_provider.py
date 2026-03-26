"""
src/core/news_provider.py
Fetches financial news from the Polygon.io News API v2.

Uses the same POLYGON_API_KEY as DataProvider.  All failures are
graceful — the provider returns an empty list so that AI analysis
can proceed without news context.
"""

from __future__ import annotations

import logging
import time
from datetime import UTC, datetime, timedelta

import requests

from config import settings
from src.models.news_schemas import NewsArticle

logger = logging.getLogger(__name__)

POLYGON_BASE_URL = "https://api.polygon.io"
_CACHE_TTL_SECONDS = 300  # 5 minutes


class NewsProvider:
    """Fetches and caches financial news from Polygon.io News API v2."""

    def __init__(self) -> None:
        self._cache: dict[str, tuple[list[NewsArticle], float]] = {}

    def fetch_news(
        self,
        symbol: str,
        *,
        limit: int | None = None,
        max_age_hours: int | None = None,
    ) -> list[NewsArticle]:
        """Fetch recent news articles for a ticker symbol.

        Args:
            symbol: Trading symbol (e.g. ``"AAPL"``).
            limit: Max articles to return.  Defaults to ``settings.NEWS_MAX_ARTICLES``.
            max_age_hours: Only include articles published within this many hours.
                Defaults to ``settings.NEWS_MAX_AGE_HOURS``.

        Returns:
            List of :class:`NewsArticle`, possibly empty on error or
            when no articles match.
        """
        if not settings.NEWS_ENABLED:
            return []

        api_key = settings.POLYGON_API_KEY
        if not api_key:
            logger.debug("NEWS: POLYGON_API_KEY not set — skipping news fetch")
            return []

        if limit is None:
            limit = settings.NEWS_MAX_ARTICLES
        if max_age_hours is None:
            max_age_hours = settings.NEWS_MAX_AGE_HOURS

        symbol = symbol.strip().upper()

        cached = self._read_cache(symbol)
        if cached is not None:
            return cached[:limit]

        articles = self._fetch_from_polygon(symbol, api_key, limit, max_age_hours)
        articles = self._interleave_sources(articles)
        self._write_cache(symbol, articles)
        return articles[:limit]

    # ------------------------------------------------------------------
    # Cache helpers
    # ------------------------------------------------------------------

    def _read_cache(self, symbol: str) -> list[NewsArticle] | None:
        entry = self._cache.get(symbol)
        if entry is None:
            return None
        articles, ts = entry
        if time.monotonic() - ts > _CACHE_TTL_SECONDS:
            del self._cache[symbol]
            return None
        return articles

    def _write_cache(self, symbol: str, articles: list[NewsArticle]) -> None:
        self._cache[symbol] = (articles, time.monotonic())

    def invalidate_cache(self, symbol: str | None = None) -> None:
        """Drop cached news for *symbol*, or all if ``None``."""
        if symbol is None:
            self._cache.clear()
        else:
            self._cache.pop(symbol.upper(), None)

    # ------------------------------------------------------------------
    # Polygon HTTP
    # ------------------------------------------------------------------

    def _fetch_from_polygon(
        self,
        symbol: str,
        api_key: str,
        limit: int,
        max_age_hours: int,
    ) -> list[NewsArticle]:
        url = f"{POLYGON_BASE_URL}/v2/reference/news"
        params = {
            "ticker": symbol,
            "limit": min(limit * 2, 50),  # over-fetch to account for age filter
            "order": "desc",
            "sort": "published_utc",
            "apiKey": api_key,
        }

        try:
            response = requests.get(url, params=params, timeout=10)
        except requests.RequestException as exc:
            logger.warning("NEWS: network error fetching news for %s: %s", symbol, exc)
            return []

        if response.status_code == 429:
            logger.warning("NEWS: rate-limited while fetching news for %s", symbol)
            return []

        if response.status_code == 403:
            logger.error(
                "NEWS: 403 Forbidden for %s — Polygon plan may not include News API; disabling",
                symbol,
            )
            settings.NEWS_ENABLED = False
            return []

        if response.status_code != 200:
            logger.warning("NEWS: unexpected status %d for %s", response.status_code, symbol)
            return []

        try:
            body = response.json()
        except ValueError:
            logger.warning("NEWS: invalid JSON response for %s", symbol)
            return []

        results = body.get("results") or []
        if not results:
            logger.debug("NEWS: no articles returned for %s", symbol)
            return []

        cutoff = datetime.now(tz=UTC) - timedelta(hours=max_age_hours)
        articles: list[NewsArticle] = []
        for item in results:
            article = self._parse_article(item, symbol, cutoff)
            if article is not None:
                articles.append(article)

        logger.info(
            "NEWS: fetched %d articles for %s (%d after age filter)",
            len(results),
            symbol,
            len(articles),
        )
        return articles

    # ------------------------------------------------------------------
    # Parsing
    # ------------------------------------------------------------------

    @staticmethod
    def _interleave_sources(articles: list[NewsArticle]) -> list[NewsArticle]:
        """Interleave articles by source to reduce single-publisher dominance."""
        if len(articles) < 2:
            return articles

        source_order: list[str] = []
        buckets: dict[str, list[NewsArticle]] = {}
        for article in articles:
            source = (article.source or "Unknown").strip() or "Unknown"
            if source not in buckets:
                buckets[source] = []
                source_order.append(source)
            buckets[source].append(article)

        if len(source_order) < 2:
            return articles

        interleaved: list[NewsArticle] = []
        idx = 0
        while True:
            added = False
            for source in source_order:
                source_articles = buckets[source]
                if idx < len(source_articles):
                    interleaved.append(source_articles[idx])
                    added = True
            if not added:
                break
            idx += 1

        return interleaved

    @staticmethod
    def _parse_article(
        item: dict,
        target_symbol: str,
        cutoff: datetime,
    ) -> NewsArticle | None:
        """Parse a single Polygon news result into a :class:`NewsArticle`.

        Returns ``None`` if the article is older than *cutoff*.
        """
        published_str: str = item.get("published_utc", "")
        if published_str:
            try:
                pub_dt = datetime.fromisoformat(published_str.replace("Z", "+00:00"))
                if pub_dt < cutoff:
                    return None
            except (ValueError, TypeError):
                pass

        sentiment: str | None = None
        sentiment_reasoning: str | None = None
        for insight in item.get("insights") or []:
            if insight.get("ticker", "").upper() == target_symbol:
                sentiment = insight.get("sentiment")
                sentiment_reasoning = insight.get("sentiment_reasoning")
                break

        publisher = item.get("publisher") or {}
        return NewsArticle(
            title=item.get("title", ""),
            description=item.get("description", ""),
            published_utc=published_str,
            source=publisher.get("name", "Unknown"),
            url=item.get("article_url", ""),
            sentiment=sentiment,
            sentiment_reasoning=sentiment_reasoning,
            tickers=item.get("tickers") or [],
            keywords=item.get("keywords") or [],
        )
