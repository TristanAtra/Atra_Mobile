"""
src/routers/health.py
Health check and cache monitoring endpoints.
"""

from fastapi import APIRouter

from src.core.dependencies import shared_data_provider

router = APIRouter()


@router.get("/")
def health_check() -> dict[str, str]:
    return {"status": "running"}


@router.get("/cache/stats")
def get_cache_stats() -> dict:
    """Get cache statistics for monitoring."""
    return shared_data_provider.get_cache_stats()
