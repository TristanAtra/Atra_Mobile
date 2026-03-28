"""
Tests for the NewsProvider (Polygon.io News API v2 integration).

All HTTP calls are mocked — no real API calls are made.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
import requests

from src.core.news_provider import _CACHE_TTL_SECONDS, NewsProvider
from src.models.news_schemas import NewsArticle


def _recent_utc_iso(hours_ago: float = 1.0) -> str:
    """ISO timestamp within NEWS_MAX_AGE_HOURS (fixtures must stay fresh vs. wall clock)."""
    return (datetime.now(UTC) - timedelta(hours=hours_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

POLYGON_NEWS_RESPONSE = {
    "status": "OK",
    "count": 3,
    "results": [
        {
            "id": "abc123",
            "title": "Apple Beats Q3 Earnings",
            "description": "Strong revenue growth and services expansion.",
            "published_utc": _recent_utc_iso(1),
            "article_url": "https://example.com/apple-q3",
            "publisher": {"name": "Benzinga", "homepage_url": "https://benzinga.com"},
            "tickers": ["AAPL"],
            "keywords": ["earnings", "apple"],
            "insights": [
                {
                    "ticker": "AAPL",
                    "sentiment": "positive",
                    "sentiment_reasoning": "Strong revenue growth and services expansion.",
                }
            ],
        },
        {
            "id": "def456",
            "title": "Fed Holds Rates Steady",
            "description": "Central bank maintains current rates.",
            "published_utc": _recent_utc_iso(2),
            "article_url": "https://example.com/fed-rates",
            "publisher": {"name": "Reuters"},
            "tickers": ["AAPL", "MSFT"],
            "keywords": ["fed", "rates"],
            "insights": [
                {
                    "ticker": "AAPL",
                    "sentiment": "neutral",
                    "sentiment_reasoning": "Broad macro topic, not specific to Apple.",
                }
            ],
        },
        {
            "id": "ghi789",
            "title": "iPhone Sales Slow in China",
            "description": "Declining market share in key region.",
            "published_utc": _recent_utc_iso(80),
            "article_url": "https://example.com/iphone-china",
            "publisher": {"name": "CNBC"},
            "tickers": ["AAPL"],
            "keywords": ["iphone", "china"],
            "insights": [
                {
                    "ticker": "AAPL",
                    "sentiment": "negative",
                    "sentiment_reasoning": "Declining market share in key growth region.",
                }
            ],
        },
    ],
}


@pytest.fixture
def provider() -> NewsProvider:
    return NewsProvider()


@pytest.fixture
def mock_settings():
    """Patch settings for all tests so NEWS_ENABLED=True and POLYGON_API_KEY is set."""
    with (
        patch("src.core.news_provider.settings") as mock_s,
    ):
        mock_s.NEWS_ENABLED = True
        mock_s.POLYGON_API_KEY = "test-key"
        mock_s.NEWS_MAX_ARTICLES = 5
        mock_s.NEWS_MAX_AGE_HOURS = 72
        yield mock_s


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------


class TestFetchNewsHappyPath:
    def test_parses_articles_correctly(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = POLYGON_NEWS_RESPONSE

        with patch("src.core.news_provider.requests.get", return_value=mock_resp):
            articles = provider.fetch_news("AAPL")

        assert len(articles) == 2
        assert all(isinstance(a, NewsArticle) for a in articles)
        assert articles[0].title == "Apple Beats Q3 Earnings"
        assert articles[0].sentiment == "positive"
        assert articles[0].source == "Benzinga"
        assert articles[0].url == "https://example.com/apple-q3"

    def test_extracts_sentiment_for_target_ticker(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = POLYGON_NEWS_RESPONSE

        with patch("src.core.news_provider.requests.get", return_value=mock_resp):
            articles = provider.fetch_news("AAPL")

        assert len(articles) == 2
        assert articles[0].sentiment == "positive"
        assert articles[1].sentiment == "neutral"

    def test_respects_limit(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = POLYGON_NEWS_RESPONSE

        with patch("src.core.news_provider.requests.get", return_value=mock_resp):
            articles = provider.fetch_news("AAPL", limit=2)

        assert len(articles) == 2

    def test_interleaves_sources_to_improve_diversity(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        skewed_response = {
            "status": "OK",
            "count": 4,
            "results": [
                {
                    "title": "SourceA 1",
                    "description": "d1",
                    "published_utc": _recent_utc_iso(1),
                    "article_url": "https://example.com/a1",
                    "publisher": {"name": "SourceA"},
                    "tickers": ["AAPL"],
                    "insights": [],
                },
                {
                    "title": "SourceA 2",
                    "description": "d2",
                    "published_utc": _recent_utc_iso(2),
                    "article_url": "https://example.com/a2",
                    "publisher": {"name": "SourceA"},
                    "tickers": ["AAPL"],
                    "insights": [],
                },
                {
                    "title": "SourceA 3",
                    "description": "d3",
                    "published_utc": _recent_utc_iso(3),
                    "article_url": "https://example.com/a3",
                    "publisher": {"name": "SourceA"},
                    "tickers": ["AAPL"],
                    "insights": [],
                },
                {
                    "title": "SourceB 1",
                    "description": "d4",
                    "published_utc": _recent_utc_iso(4),
                    "article_url": "https://example.com/b1",
                    "publisher": {"name": "SourceB"},
                    "tickers": ["AAPL"],
                    "insights": [],
                },
            ],
        }
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = skewed_response

        with patch("src.core.news_provider.requests.get", return_value=mock_resp):
            articles = provider.fetch_news("AAPL", limit=4)

        assert [a.source for a in articles] == ["SourceA", "SourceB", "SourceA", "SourceA"]


# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------


class TestNewsCache:
    def test_cache_hit_avoids_http_call(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = POLYGON_NEWS_RESPONSE

        with patch("src.core.news_provider.requests.get", return_value=mock_resp) as mock_get:
            first = provider.fetch_news("AAPL")
            second = provider.fetch_news("AAPL")

        mock_get.assert_called_once()
        assert first == second

    def test_cache_expires(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = POLYGON_NEWS_RESPONSE

        with (
            patch("src.core.news_provider.requests.get", return_value=mock_resp) as mock_get,
            patch("src.core.news_provider.time.monotonic") as mock_time,
        ):
            mock_time.return_value = 1000.0
            provider.fetch_news("AAPL")

            mock_time.return_value = 1000.0 + _CACHE_TTL_SECONDS + 1
            provider.fetch_news("AAPL")

        assert mock_get.call_count == 2

    def test_invalidate_cache(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = POLYGON_NEWS_RESPONSE

        with patch("src.core.news_provider.requests.get", return_value=mock_resp) as mock_get:
            provider.fetch_news("AAPL")
            provider.invalidate_cache("AAPL")
            provider.fetch_news("AAPL")

        assert mock_get.call_count == 2

    def test_invalidate_all_cache(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = POLYGON_NEWS_RESPONSE

        with patch("src.core.news_provider.requests.get", return_value=mock_resp) as mock_get:
            provider.fetch_news("AAPL")
            provider.fetch_news("MSFT")
            provider.invalidate_cache()
            provider.fetch_news("AAPL")

        assert mock_get.call_count == 3


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------


class TestNewsErrorHandling:
    def test_returns_empty_on_network_error(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        with patch(
            "src.core.news_provider.requests.get",
            side_effect=requests.ConnectionError("DNS failure"),
        ):
            articles = provider.fetch_news("AAPL")

        assert articles == []

    def test_returns_empty_on_timeout(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        with patch(
            "src.core.news_provider.requests.get",
            side_effect=requests.Timeout("timeout"),
        ):
            articles = provider.fetch_news("AAPL")

        assert articles == []

    def test_returns_empty_on_rate_limit(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 429

        with patch("src.core.news_provider.requests.get", return_value=mock_resp):
            articles = provider.fetch_news("AAPL")

        assert articles == []

    def test_disables_on_403(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 403

        with patch("src.core.news_provider.requests.get", return_value=mock_resp):
            articles = provider.fetch_news("AAPL")

        assert articles == []
        assert mock_settings.NEWS_ENABLED is False

    def test_returns_empty_on_unexpected_status(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 500

        with patch("src.core.news_provider.requests.get", return_value=mock_resp):
            articles = provider.fetch_news("AAPL")

        assert articles == []

    def test_returns_empty_on_invalid_json(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.side_effect = ValueError("bad json")

        with patch("src.core.news_provider.requests.get", return_value=mock_resp):
            articles = provider.fetch_news("AAPL")

        assert articles == []

    def test_returns_empty_when_no_results(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"status": "OK", "count": 0, "results": []}

        with patch("src.core.news_provider.requests.get", return_value=mock_resp):
            articles = provider.fetch_news("AAPL")

        assert articles == []


# ---------------------------------------------------------------------------
# Feature gate
# ---------------------------------------------------------------------------


class TestNewsFeatureGate:
    def test_returns_empty_when_disabled(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        mock_settings.NEWS_ENABLED = False

        with patch("src.core.news_provider.requests.get") as mock_get:
            articles = provider.fetch_news("AAPL")

        mock_get.assert_not_called()
        assert articles == []

    def test_returns_empty_when_no_api_key(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        mock_settings.POLYGON_API_KEY = ""

        with patch("src.core.news_provider.requests.get") as mock_get:
            articles = provider.fetch_news("AAPL")

        mock_get.assert_not_called()
        assert articles == []


# ---------------------------------------------------------------------------
# Age filter
# ---------------------------------------------------------------------------


class TestNewsAgeFilter:
    def test_filters_old_articles(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        old_response = {
            "status": "OK",
            "count": 1,
            "results": [
                {
                    "title": "Ancient News",
                    "description": "Very old article.",
                    "published_utc": "2020-01-01T00:00:00Z",
                    "article_url": "https://example.com/old",
                    "publisher": {"name": "OldSource"},
                    "tickers": ["AAPL"],
                    "insights": [],
                },
            ],
        }
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = old_response

        with patch("src.core.news_provider.requests.get", return_value=mock_resp):
            articles = provider.fetch_news("AAPL")

        assert articles == []


# ---------------------------------------------------------------------------
# Sentiment extraction
# ---------------------------------------------------------------------------


class TestSentimentExtraction:
    def test_no_insights_yields_none_sentiment(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        response = {
            "status": "OK",
            "count": 1,
            "results": [
                {
                    "title": "Generic News",
                    "description": "No insights.",
                    "published_utc": _recent_utc_iso(1),
                    "article_url": "https://example.com/generic",
                    "publisher": {"name": "Source"},
                    "tickers": ["AAPL"],
                },
            ],
        }
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = response

        with patch("src.core.news_provider.requests.get", return_value=mock_resp):
            articles = provider.fetch_news("AAPL")

        assert len(articles) == 1
        assert articles[0].sentiment is None

    def test_extracts_only_matching_ticker_sentiment(self, provider: NewsProvider, mock_settings: MagicMock) -> None:
        response = {
            "status": "OK",
            "count": 1,
            "results": [
                {
                    "title": "Multi-ticker Article",
                    "description": "Discusses both AAPL and MSFT.",
                    "published_utc": _recent_utc_iso(1),
                    "article_url": "https://example.com/multi",
                    "publisher": {"name": "Source"},
                    "tickers": ["AAPL", "MSFT"],
                    "insights": [
                        {"ticker": "MSFT", "sentiment": "negative", "sentiment_reasoning": "Bad for MSFT"},
                        {"ticker": "AAPL", "sentiment": "positive", "sentiment_reasoning": "Good for AAPL"},
                    ],
                },
            ],
        }
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = response

        with patch("src.core.news_provider.requests.get", return_value=mock_resp):
            articles = provider.fetch_news("AAPL")

        assert articles[0].sentiment == "positive"
        assert articles[0].sentiment_reasoning == "Good for AAPL"


class TestSourceDiversification:
    def test_interleaves_same_source_articles(self, provider: NewsProvider) -> None:
        articles = [
            NewsArticle(
                title="A1",
                description="",
                published_utc="2026-03-24T12:00:00Z",
                source="SourceA",
                url="https://example.com/a1",
            ),
            NewsArticle(
                title="A2",
                description="",
                published_utc="2026-03-24T11:00:00Z",
                source="SourceA",
                url="https://example.com/a2",
            ),
            NewsArticle(
                title="B1",
                description="",
                published_utc="2026-03-24T10:00:00Z",
                source="SourceB",
                url="https://example.com/b1",
            ),
            NewsArticle(
                title="B2",
                description="",
                published_utc="2026-03-24T09:00:00Z",
                source="SourceB",
                url="https://example.com/b2",
            ),
        ]

        reordered = provider._interleave_sources(articles)
        assert [a.title for a in reordered] == ["A1", "B1", "A2", "B2"]
