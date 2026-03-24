"""
src/core/dependencies.py
Shared singleton instances used across routers and api.py.
"""

import logging

from config import settings
from src.core.data_provider import DataProvider
from src.core.news_provider import NewsProvider

logger = logging.getLogger(__name__)

shared_data_provider = DataProvider()
shared_news_provider = NewsProvider()


def _init_redis_client():
    if not settings.REDIS_ENABLED:
        return None
    try:
        import redis  # type: ignore
    except Exception as exc:
        logger.warning(f"Redis not available: {exc}")
        return None
    try:
        client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)
        client.ping()
        return client
    except Exception as exc:
        logger.warning(f"Redis connection failed: {exc}")
        return None


redis_client = _init_redis_client()
