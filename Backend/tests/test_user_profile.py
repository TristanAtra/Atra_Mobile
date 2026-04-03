"""
Tests for the user trading profile feature (Phase 3).

Covers:
- UserProfile Pydantic model
- build_user_context_block helper
- get_qa_prompt / get_agent_prompt with profile injection
- /user/profile GET and PUT endpoints (mocked Supabase)
- AI prompt includes user context when profile provided
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

# ──────────────────────────────────────────────────────────────
# UserProfile model
# ──────────────────────────────────────────────────────────────


class TestUserProfileModel:
    def test_all_fields_optional(self):
        from src.models.user_profile import UserProfile

        profile = UserProfile()
        assert profile.experience_level is None
        assert profile.trading_style is None
        assert profile.risk_tolerance is None
        assert profile.preferred_markets is None
        assert profile.communication_tone is None

    def test_full_profile(self):
        from src.models.user_profile import UserProfile

        profile = UserProfile(
            experience_level="intermediate",
            trading_style="swing",
            risk_tolerance="medium",
            preferred_markets=["stocks", "crypto"],
            communication_tone="professional",
        )
        assert profile.experience_level == "intermediate"
        assert profile.preferred_markets == ["stocks", "crypto"]

    def test_invalid_experience_level_raises(self):
        from pydantic import ValidationError

        from src.models.user_profile import UserProfile

        with pytest.raises(ValidationError):
            UserProfile(experience_level="expert")  # type: ignore[arg-type]

    def test_invalid_trading_style_raises(self):
        from pydantic import ValidationError

        from src.models.user_profile import UserProfile

        with pytest.raises(ValidationError):
            UserProfile(trading_style="scalping")  # type: ignore[arg-type]


# ──────────────────────────────────────────────────────────────
# build_user_context_block
# ──────────────────────────────────────────────────────────────


class TestBuildUserContextBlock:
    def test_none_profile_returns_empty_string(self):
        from src.core.ai.prompts import build_user_context_block

        assert build_user_context_block(None) == ""

    def test_empty_profile_returns_empty_string(self):
        from src.core.ai.prompts import build_user_context_block
        from src.models.user_profile import UserProfile

        assert build_user_context_block(UserProfile()) == ""

    def test_full_profile_includes_all_fields(self):
        from src.core.ai.prompts import build_user_context_block
        from src.models.user_profile import UserProfile

        profile = UserProfile(
            experience_level="intermediate",
            trading_style="swing",
            risk_tolerance="medium",
            preferred_markets=["stocks"],
            communication_tone="professional",
        )
        result = build_user_context_block(profile)

        assert "## User Personalization" in result
        assert "INTERMEDIATE" in result
        assert "Analysis Focus" in result
        assert "Risk Framing" in result
        assert "stocks" in result
        assert "Communication" in result

    def test_partial_profile_only_includes_set_fields(self):
        from src.core.ai.prompts import build_user_context_block
        from src.models.user_profile import UserProfile

        profile = UserProfile(experience_level="beginner")
        result = build_user_context_block(profile)

        assert "## User Personalization" in result
        assert "BEGINNER" in result
        assert "Analysis Focus" not in result
        assert "Risk Framing" not in result

    def test_day_trading_style_mapped_correctly(self):
        from src.core.ai.prompts import build_user_context_block
        from src.models.user_profile import UserProfile

        profile = UserProfile(trading_style="day_trading")
        result = build_user_context_block(profile)
        assert "intraday" in result

    def test_long_term_style_mapped_correctly(self):
        from src.core.ai.prompts import build_user_context_block
        from src.models.user_profile import UserProfile

        profile = UserProfile(trading_style="long_term")
        result = build_user_context_block(profile)
        assert "weekly and monthly" in result


# ──────────────────────────────────────────────────────────────
# get_qa_prompt and get_agent_prompt with profile
# ──────────────────────────────────────────────────────────────


class TestPromptWithProfile:
    def test_get_qa_prompt_without_profile(self):
        from src.core.ai.prompts import get_qa_prompt

        prompt = get_qa_prompt()
        assert "technical analyst assistant" in prompt
        assert "## User Personalization" not in prompt

    def test_get_qa_prompt_with_profile_prepends_context(self):
        from src.core.ai.prompts import get_qa_prompt
        from src.models.user_profile import UserProfile

        profile = UserProfile(experience_level="advanced", communication_tone="casual")
        prompt = get_qa_prompt(profile=profile)

        assert "## User Personalization" in prompt
        assert "ADVANCED" in prompt
        assert "conversational" in prompt
        assert "technical analyst assistant" in prompt

    def test_get_agent_prompt_without_profile(self):
        from src.core.ai.prompts import get_agent_prompt

        prompt = get_agent_prompt()
        assert "dedicated trading analyst" in prompt
        assert "## User Personalization" not in prompt

    def test_get_agent_prompt_with_profile_prepends_context(self):
        from src.core.ai.prompts import get_agent_prompt
        from src.models.user_profile import UserProfile

        profile = UserProfile(experience_level="beginner", risk_tolerance="low")
        prompt = get_agent_prompt(profile=profile)

        assert "## User Personalization" in prompt
        assert "BEGINNER" in prompt
        assert "LOW risk tolerance" in prompt
        assert "dedicated trading analyst" in prompt

    def test_user_context_block_appears_before_main_prompt(self):
        """User context should be first so the LLM reads it before role instructions."""
        from src.core.ai.prompts import get_agent_prompt
        from src.models.user_profile import UserProfile

        profile = UserProfile(experience_level="intermediate")
        prompt = get_agent_prompt(profile=profile)

        ctx_pos = prompt.index("## User Personalization")
        role_pos = prompt.index("dedicated trading analyst")
        assert ctx_pos < role_pos


# ──────────────────────────────────────────────────────────────
# /user/profile GET endpoint
# ──────────────────────────────────────────────────────────────


class TestGetUserProfileEndpoint:
    def _make_request_state(self, user_id: str = "test-user-id"):
        state = SimpleNamespace(user_id=user_id)
        return state

    def test_returns_404_when_no_profile(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        from src.routers.user_profile import router

        app = FastAPI()
        app.include_router(router)

        mock_result = SimpleNamespace(data=[])
        mock_table = MagicMock()
        mock_table.select.return_value.eq.return_value.execute.return_value = mock_result

        mock_client = MagicMock()
        mock_client.table.return_value = mock_table

        import src.routers.user_profile as profile_module

        with patch.object(profile_module, "_supabase_client", mock_client):
            client = TestClient(app)

            from starlette.middleware.base import BaseHTTPMiddleware

            class InjectUserIdMiddleware(BaseHTTPMiddleware):
                async def dispatch(self, request, call_next):
                    request.state.user_id = "test-user-id"
                    return await call_next(request)

            app.add_middleware(InjectUserIdMiddleware)

            response = client.get("/user/profile")
            assert response.status_code == 404
            assert "not found" in response.json()["detail"].lower()

    def test_returns_profile_when_found(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from starlette.middleware.base import BaseHTTPMiddleware

        from src.routers.user_profile import router

        row = {
            "user_id": "test-user-id",
            "experience_level": "intermediate",
            "trading_style": "swing",
            "risk_tolerance": "medium",
            "preferred_markets": ["stocks"],
            "communication_tone": "professional",
        }

        mock_result = SimpleNamespace(data=[row])
        mock_table = MagicMock()
        mock_table.select.return_value.eq.return_value.execute.return_value = mock_result

        mock_client = MagicMock()
        mock_client.table.return_value = mock_table

        app = FastAPI()

        class InjectUserIdMiddleware(BaseHTTPMiddleware):
            async def dispatch(self, request, call_next):
                request.state.user_id = "test-user-id"
                return await call_next(request)

        app.add_middleware(InjectUserIdMiddleware)
        app.include_router(router)

        import src.routers.user_profile as profile_module

        with patch.object(profile_module, "_supabase_client", mock_client):
            client = TestClient(app)
            response = client.get("/user/profile")
            assert response.status_code == 200
            data = response.json()
            assert data["user_id"] == "test-user-id"
            assert data["experience_level"] == "intermediate"
            assert data["trading_style"] == "swing"


# ──────────────────────────────────────────────────────────────
# /user/profile PUT endpoint
# ──────────────────────────────────────────────────────────────


class TestPutUserProfileEndpoint:
    def test_creates_profile(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from starlette.middleware.base import BaseHTTPMiddleware

        from src.routers.user_profile import router

        upserted_row = {
            "user_id": "test-user-id",
            "experience_level": "beginner",
            "trading_style": "long_term",
            "risk_tolerance": "low",
            "preferred_markets": None,
            "communication_tone": "educational",
        }

        mock_result = SimpleNamespace(data=[upserted_row])
        mock_table = MagicMock()
        mock_table.upsert.return_value.execute.return_value = mock_result

        mock_client = MagicMock()
        mock_client.table.return_value = mock_table

        app = FastAPI()

        class InjectUserIdMiddleware(BaseHTTPMiddleware):
            async def dispatch(self, request, call_next):
                request.state.user_id = "test-user-id"
                return await call_next(request)

        app.add_middleware(InjectUserIdMiddleware)
        app.include_router(router)

        import src.routers.user_profile as profile_module

        with patch.object(profile_module, "_supabase_client", mock_client):
            client = TestClient(app)
            response = client.put(
                "/user/profile",
                json={
                    "experience_level": "beginner",
                    "trading_style": "long_term",
                    "risk_tolerance": "low",
                    "communication_tone": "educational",
                },
            )
            assert response.status_code == 200
            data = response.json()
            assert data["experience_level"] == "beginner"
            assert data["communication_tone"] == "educational"

    def test_partial_update_only_sends_provided_fields(self):
        """Partial saves (wizard step-by-step) only upsert non-None fields."""
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from starlette.middleware.base import BaseHTTPMiddleware

        from src.routers.user_profile import router

        captured_upsert_data: dict = {}

        def fake_upsert(data, **kwargs):
            captured_upsert_data.update(data)
            mock_result = SimpleNamespace(data=[{**data}])
            mock_exec = MagicMock()
            mock_exec.execute.return_value = mock_result
            return mock_exec

        mock_table = MagicMock()
        mock_table.upsert.side_effect = fake_upsert

        mock_client = MagicMock()
        mock_client.table.return_value = mock_table

        app = FastAPI()

        class InjectUserIdMiddleware(BaseHTTPMiddleware):
            async def dispatch(self, request, call_next):
                request.state.user_id = "test-user-id"
                return await call_next(request)

        app.add_middleware(InjectUserIdMiddleware)
        app.include_router(router)

        import src.routers.user_profile as profile_module

        with patch.object(profile_module, "_supabase_client", mock_client):
            client = TestClient(app)
            client.put("/user/profile", json={"experience_level": "advanced"})

        assert "experience_level" in captured_upsert_data
        assert "trading_style" not in captured_upsert_data
        assert "risk_tolerance" not in captured_upsert_data


# ──────────────────────────────────────────────────────────────
# Supabase unavailable → 503
# ──────────────────────────────────────────────────────────────


class TestProfileEndpointServiceUnavailable:
    def test_get_returns_503_when_supabase_unavailable(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from starlette.middleware.base import BaseHTTPMiddleware

        from src.routers.user_profile import router

        app = FastAPI()

        class InjectUserIdMiddleware(BaseHTTPMiddleware):
            async def dispatch(self, request, call_next):
                request.state.user_id = "test-user-id"
                return await call_next(request)

        app.add_middleware(InjectUserIdMiddleware)
        app.include_router(router)

        import src.routers.user_profile as profile_module

        with patch.object(profile_module, "_supabase_client", None):
            client = TestClient(app)
            response = client.get("/user/profile")
            assert response.status_code == 503

    def test_put_returns_503_when_supabase_unavailable(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from starlette.middleware.base import BaseHTTPMiddleware

        from src.routers.user_profile import router

        app = FastAPI()

        class InjectUserIdMiddleware(BaseHTTPMiddleware):
            async def dispatch(self, request, call_next):
                request.state.user_id = "test-user-id"
                return await call_next(request)

        app.add_middleware(InjectUserIdMiddleware)
        app.include_router(router)

        import src.routers.user_profile as profile_module

        with patch.object(profile_module, "_supabase_client", None):
            client = TestClient(app)
            response = client.put("/user/profile", json={"experience_level": "beginner"})
            assert response.status_code == 503
