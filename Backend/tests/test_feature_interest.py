"""
Tests for the feature interest tracking system.

Covers:
- FeatureInterestRequest Pydantic model validation
- POST /user/feature-interest (create + idempotent duplicate)
- GET /user/feature-interest (list user interests)
- GET /features/interest-counts (public aggregate counts)
- 401 when user_id is missing
- 503 when Supabase is unavailable
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

# ──────────────────────────────────────────────────────────────
# Pydantic model validation
# ──────────────────────────────────────────────────────────────


class TestFeatureInterestModels:
    def test_valid_feature_key(self):
        from src.models.feature_interest import FeatureInterestRequest

        req = FeatureInterestRequest(feature_key="paper_trading")
        assert req.feature_key == "paper_trading"

    def test_empty_feature_key_rejected(self):
        from pydantic import ValidationError

        from src.models.feature_interest import FeatureInterestRequest

        with pytest.raises(ValidationError):
            FeatureInterestRequest(feature_key="")

    def test_too_long_feature_key_rejected(self):
        from pydantic import ValidationError

        from src.models.feature_interest import FeatureInterestRequest

        with pytest.raises(ValidationError):
            FeatureInterestRequest(feature_key="x" * 101)

    def test_interest_counts_model(self):
        from src.models.feature_interest import FeatureInterestCounts

        counts = FeatureInterestCounts(counts={"paper_trading": 5, "price_alerts": 3})
        assert counts.counts["paper_trading"] == 5

    def test_interest_response_model(self):
        from src.models.feature_interest import FeatureInterestItem, FeatureInterestResponse

        resp = FeatureInterestResponse(
            interests=[FeatureInterestItem(feature_key="paper_trading", created_at="2026-04-05T00:00:00Z")]
        )
        assert len(resp.interests) == 1
        assert resp.interests[0].feature_key == "paper_trading"


# ──────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────


def _build_app(with_auth_user: str | None = "test-user-id"):
    """Create a minimal FastAPI app with the feature_interest router and optional auth."""
    from fastapi import FastAPI
    from starlette.middleware.base import BaseHTTPMiddleware

    from src.routers.feature_interest import router

    app = FastAPI()

    if with_auth_user is not None:

        class InjectUserIdMiddleware(BaseHTTPMiddleware):
            async def dispatch(self, request, call_next):
                request.state.user_id = with_auth_user
                return await call_next(request)

        app.add_middleware(InjectUserIdMiddleware)

    app.include_router(router)
    return app


def _mock_supabase_client() -> MagicMock:
    return MagicMock()


# ──────────────────────────────────────────────────────────────
# POST /user/feature-interest
# ──────────────────────────────────────────────────────────────


class TestPostFeatureInterest:
    def test_creates_record_returns_201(self):
        from fastapi.testclient import TestClient

        app = _build_app()
        mock_client = _mock_supabase_client()
        mock_table = MagicMock()
        mock_table.upsert.return_value.execute.return_value = SimpleNamespace(
            data=[{"user_id": "test-user-id", "feature_key": "paper_trading"}]
        )
        mock_client.table.return_value = mock_table

        import src.routers.feature_interest as fi_module

        with patch.object(fi_module, "_supabase_client", mock_client):
            client = TestClient(app)
            response = client.post("/user/feature-interest", json={"feature_key": "paper_trading"})
            assert response.status_code == 201
            assert response.json()["status"] == "ok"

        mock_client.table.assert_called_with("feature_interest")
        mock_table.upsert.assert_called_once()
        call_args = mock_table.upsert.call_args
        assert call_args[0][0]["feature_key"] == "paper_trading"
        assert call_args[0][0]["user_id"] == "test-user-id"

    def test_duplicate_is_idempotent_returns_201(self):
        from fastapi.testclient import TestClient

        app = _build_app()
        mock_client = _mock_supabase_client()
        mock_table = MagicMock()
        mock_table.upsert.return_value.execute.return_value = SimpleNamespace(
            data=[{"user_id": "test-user-id", "feature_key": "paper_trading"}]
        )
        mock_client.table.return_value = mock_table

        import src.routers.feature_interest as fi_module

        with patch.object(fi_module, "_supabase_client", mock_client):
            client = TestClient(app)
            # First request
            resp1 = client.post("/user/feature-interest", json={"feature_key": "paper_trading"})
            # Second request (duplicate) — should also succeed
            resp2 = client.post("/user/feature-interest", json={"feature_key": "paper_trading"})
            assert resp1.status_code == 201
            assert resp2.status_code == 201

        # on_conflict should be set for idempotent upsert
        call_kwargs = mock_table.upsert.call_args[1]
        assert call_kwargs.get("on_conflict") == "user_id,feature_key"

    def test_post_returns_401_without_user_id(self):
        from fastapi.testclient import TestClient

        app = _build_app(with_auth_user=None)
        mock_client = _mock_supabase_client()

        import src.routers.feature_interest as fi_module

        with patch.object(fi_module, "_supabase_client", mock_client):
            client = TestClient(app)
            response = client.post("/user/feature-interest", json={"feature_key": "paper_trading"})
            assert response.status_code == 401

    def test_post_invalid_feature_key_returns_422(self):
        from fastapi.testclient import TestClient

        app = _build_app()
        mock_client = _mock_supabase_client()

        import src.routers.feature_interest as fi_module

        with patch.object(fi_module, "_supabase_client", mock_client):
            client = TestClient(app)
            response = client.post("/user/feature-interest", json={"feature_key": ""})
            assert response.status_code == 422


# ──────────────────────────────────────────────────────────────
# GET /user/feature-interest
# ──────────────────────────────────────────────────────────────


class TestGetFeatureInterests:
    def test_returns_user_interests(self):
        from fastapi.testclient import TestClient

        app = _build_app()
        mock_client = _mock_supabase_client()
        mock_table = MagicMock()
        mock_table.select.return_value.eq.return_value.order.return_value.execute.return_value = SimpleNamespace(
            data=[
                {"feature_key": "paper_trading", "created_at": "2026-04-05T10:00:00Z"},
                {"feature_key": "price_alerts", "created_at": "2026-04-05T09:00:00Z"},
            ]
        )
        mock_client.table.return_value = mock_table

        import src.routers.feature_interest as fi_module

        with patch.object(fi_module, "_supabase_client", mock_client):
            client = TestClient(app)
            response = client.get("/user/feature-interest")
            assert response.status_code == 200
            data = response.json()
            assert len(data["interests"]) == 2
            assert data["interests"][0]["feature_key"] == "paper_trading"
            assert data["interests"][1]["feature_key"] == "price_alerts"

    def test_returns_empty_list_when_no_interests(self):
        from fastapi.testclient import TestClient

        app = _build_app()
        mock_client = _mock_supabase_client()
        mock_table = MagicMock()
        mock_table.select.return_value.eq.return_value.order.return_value.execute.return_value = SimpleNamespace(
            data=[]
        )
        mock_client.table.return_value = mock_table

        import src.routers.feature_interest as fi_module

        with patch.object(fi_module, "_supabase_client", mock_client):
            client = TestClient(app)
            response = client.get("/user/feature-interest")
            assert response.status_code == 200
            assert response.json()["interests"] == []

    def test_get_returns_401_without_user_id(self):
        from fastapi.testclient import TestClient

        app = _build_app(with_auth_user=None)
        mock_client = _mock_supabase_client()

        import src.routers.feature_interest as fi_module

        with patch.object(fi_module, "_supabase_client", mock_client):
            client = TestClient(app)
            response = client.get("/user/feature-interest")
            assert response.status_code == 401


# ──────────────────────────────────────────────────────────────
# GET /features/interest-counts (public)
# ──────────────────────────────────────────────────────────────


class TestGetFeatureInterestCounts:
    def test_returns_aggregate_counts(self):
        from fastapi.testclient import TestClient

        app = _build_app(with_auth_user=None)  # public, no auth needed
        mock_client = _mock_supabase_client()
        mock_table = MagicMock()
        mock_table.select.return_value.execute.return_value = SimpleNamespace(
            data=[
                {"feature_key": "paper_trading"},
                {"feature_key": "paper_trading"},
                {"feature_key": "paper_trading"},
                {"feature_key": "price_alerts"},
                {"feature_key": "price_alerts"},
            ]
        )
        mock_client.table.return_value = mock_table

        import src.routers.feature_interest as fi_module

        with patch.object(fi_module, "_supabase_client", mock_client):
            client = TestClient(app)
            response = client.get("/features/interest-counts")
            assert response.status_code == 200
            counts = response.json()["counts"]
            assert counts["paper_trading"] == 3
            assert counts["price_alerts"] == 2

    def test_returns_empty_counts_when_no_data(self):
        from fastapi.testclient import TestClient

        app = _build_app(with_auth_user=None)
        mock_client = _mock_supabase_client()
        mock_table = MagicMock()
        mock_table.select.return_value.execute.return_value = SimpleNamespace(data=[])
        mock_client.table.return_value = mock_table

        import src.routers.feature_interest as fi_module

        with patch.object(fi_module, "_supabase_client", mock_client):
            client = TestClient(app)
            response = client.get("/features/interest-counts")
            assert response.status_code == 200
            assert response.json()["counts"] == {}


# ──────────────────────────────────────────────────────────────
# Supabase unavailable → 503
# ──────────────────────────────────────────────────────────────


class TestFeatureInterestServiceUnavailable:
    def test_post_returns_503_when_supabase_unavailable(self):
        from fastapi.testclient import TestClient

        app = _build_app()

        import src.routers.feature_interest as fi_module

        with patch.object(fi_module, "_supabase_client", None):
            client = TestClient(app)
            response = client.post("/user/feature-interest", json={"feature_key": "paper_trading"})
            assert response.status_code == 503

    def test_get_returns_503_when_supabase_unavailable(self):
        from fastapi.testclient import TestClient

        app = _build_app()

        import src.routers.feature_interest as fi_module

        with patch.object(fi_module, "_supabase_client", None):
            client = TestClient(app)
            response = client.get("/user/feature-interest")
            assert response.status_code == 503

    def test_counts_returns_503_when_supabase_unavailable(self):
        from fastapi.testclient import TestClient

        app = _build_app(with_auth_user=None)

        import src.routers.feature_interest as fi_module

        with patch.object(fi_module, "_supabase_client", None):
            client = TestClient(app)
            response = client.get("/features/interest-counts")
            assert response.status_code == 503
