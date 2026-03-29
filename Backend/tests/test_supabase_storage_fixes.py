"""
Tests for Supabase storage fixes (Phase 1 and Phase 2).

Covers:
- startup validation: raises RuntimeError when SUPABASE_SERVICE_ROLE_KEY missing + backend=supabase
- startup validation: does NOT raise when backend=file and key missing
- startup validation: logs warning when backend=file and key missing
- has_data() logs a warning when the Supabase client raises an exception
- user profile Supabase client is cached as a module-level singleton
- _refresh_historical_tail only upserts new_df, not the full combined dataset
"""

from __future__ import annotations

import logging
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

# ---------------------------------------------------------------------------
# Startup validation tests
# ---------------------------------------------------------------------------


class TestValidateConfig:
    """Tests for the _validate_config startup hook in api.py."""

    def _make_settings(
        self,
        *,
        polygon_key: str = "poly-key",
        supabase_url: str = "https://example.supabase.co",
        service_role_key: str = "",
        store_backend: str = "file",
    ) -> SimpleNamespace:
        return SimpleNamespace(
            POLYGON_API_KEY=polygon_key,
            SUPABASE_URL=supabase_url,
            SUPABASE_SERVICE_ROLE_KEY=service_role_key,
            SUPABASE_JWT_SECRET="jwt-secret",
            HISTORICAL_STORE_BACKEND=store_backend,
            ENV="test",
        )

    def test_raises_when_supabase_backend_and_key_missing(self) -> None:
        """RuntimeError must fire at startup when backend=supabase and key absent."""
        settings = self._make_settings(store_backend="supabase", service_role_key="")

        with patch("api.settings", settings):
            from api import _validate_config

            with pytest.raises(RuntimeError, match="SUPABASE_SERVICE_ROLE_KEY"):
                _validate_config()

    def test_no_raise_when_supabase_backend_and_key_present(self) -> None:
        """No error when backend=supabase and key is set."""
        settings = self._make_settings(store_backend="supabase", service_role_key="secret-key")

        with patch("api.settings", settings):
            from api import _validate_config

            _validate_config()  # must not raise

    def test_no_raise_when_file_backend_and_key_missing(self) -> None:
        """File backend + missing service role key should not raise (key not required)."""
        settings = self._make_settings(store_backend="file", service_role_key="")

        with patch("api.settings", settings):
            from api import _validate_config

            _validate_config()  # must not raise

    def test_logs_warning_when_file_backend_and_key_missing(self, caplog) -> None:
        """A warning must be emitted when the key is absent in file-backend mode."""
        settings = self._make_settings(store_backend="file", service_role_key="")

        with patch("api.settings", settings):
            from api import _validate_config

            with caplog.at_level(logging.WARNING, logger="api"):
                _validate_config()

        warning_messages = [r.message for r in caplog.records if r.levelno == logging.WARNING]
        assert any("SUPABASE_SERVICE_ROLE_KEY" in m for m in warning_messages)

    def test_raises_when_polygon_key_missing(self) -> None:
        """Missing POLYGON_API_KEY must also raise regardless of backend."""
        settings = self._make_settings(polygon_key="", store_backend="file")

        with patch("api.settings", settings):
            from api import _validate_config

            with pytest.raises(RuntimeError, match="POLYGON_API_KEY"):
                _validate_config()

    def test_raises_when_supabase_url_missing(self) -> None:
        """Missing SUPABASE_URL must raise."""
        settings = self._make_settings(supabase_url="")

        with patch("api.settings", settings):
            from api import _validate_config

            with pytest.raises(RuntimeError, match="SUPABASE_URL"):
                _validate_config()


# ---------------------------------------------------------------------------
# has_data() warning test
# ---------------------------------------------------------------------------


class TestHasDataWarning:
    """Tests for historical_store_supabase.has_data() error visibility."""

    def test_has_data_logs_warning_on_client_exception(self, caplog) -> None:
        """has_data() must log a warning (not silently return False) when the client raises."""
        mock_client = MagicMock()
        mock_client.table.return_value.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.side_effect = (
            RuntimeError("connection refused")
        )

        with patch("src.core.historical_store_supabase._client_once", return_value=mock_client):
            from src.core.historical_store_supabase import has_data

            with caplog.at_level(logging.WARNING, logger="src.core.historical_store_supabase"):
                result = has_data("AAPL", "1d")

        assert result is False
        warning_messages = [r.message for r in caplog.records if r.levelno == logging.WARNING]
        assert any("has_data" in m or "AAPL" in m for m in warning_messages)

    def test_has_data_returns_true_when_data_present(self) -> None:
        """has_data() returns True when the client returns rows."""
        mock_client = MagicMock()
        mock_client.table.return_value.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
            {"ts": "2024-01-01T00:00:00Z"}
        ]

        with patch("src.core.historical_store_supabase._client_once", return_value=mock_client):
            from src.core.historical_store_supabase import has_data

            assert has_data("AAPL", "1d") is True

    def test_has_data_returns_false_when_no_data(self) -> None:
        """has_data() returns False when the client returns an empty list."""
        mock_client = MagicMock()
        mock_client.table.return_value.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value.data = []

        with patch("src.core.historical_store_supabase._client_once", return_value=mock_client):
            from src.core.historical_store_supabase import has_data

            assert has_data("AAPL", "1d") is False


# ---------------------------------------------------------------------------
# User profile Supabase client singleton test
# ---------------------------------------------------------------------------


class TestUserProfileClientSingleton:
    """The Supabase client in user_profile.py must be a module-level singleton."""

    def test_module_exposes_singleton_attribute(self) -> None:
        """The module must have a _supabase_client attribute (singleton pattern)."""
        import src.routers.user_profile as profile_module

        assert hasattr(profile_module, "_supabase_client"), (
            "user_profile module must expose a module-level _supabase_client singleton"
        )

    def test_get_supabase_client_returns_module_singleton(self) -> None:
        """_get_supabase_client() must return the same object as the module-level singleton."""
        import src.routers.user_profile as profile_module

        mock_client = MagicMock()
        with patch.object(profile_module, "_supabase_client", mock_client):
            result = profile_module._get_supabase_client()

        assert result is mock_client

    def test_endpoint_uses_singleton_not_new_client(self) -> None:
        """GET /user/profile must use the pre-created singleton, not create a new client."""
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from starlette.middleware.base import BaseHTTPMiddleware

        import src.routers.user_profile as profile_module
        from src.routers.user_profile import router

        mock_client = MagicMock()
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value.data = []

        app = FastAPI()

        class InjectUserIdMiddleware(BaseHTTPMiddleware):
            async def dispatch(self, request, call_next):
                request.state.user_id = "user-123"
                return await call_next(request)

        app.add_middleware(InjectUserIdMiddleware)
        app.include_router(router)

        with patch.object(profile_module, "_supabase_client", mock_client):
            client = TestClient(app)
            response = client.get("/user/profile")

        # The singleton was used (table was called), not a fresh client
        mock_client.table.assert_called()
        assert response.status_code == 404  # No data → not found


# ---------------------------------------------------------------------------
# _refresh_historical_tail: only upserts new bars
# ---------------------------------------------------------------------------


class TestRefreshHistoricalTailUpsertScope:
    """_refresh_historical_tail must only upsert new_df, not the full combined dataset."""

    def _make_ohlcv(self, n: int, start: str = "2024-01-01") -> pd.DataFrame:
        idx = pd.date_range(start, periods=n, freq="h", tz="UTC")
        return pd.DataFrame(
            {
                "open": [100.0] * n,
                "high": [101.0] * n,
                "low": [99.0] * n,
                "close": [100.5] * n,
                "volume": [1000.0] * n,
            },
            index=idx,
        )

    def test_upsert_called_with_new_df_only(self) -> None:
        """store.upsert_bars must receive only the newly fetched rows, not old + new combined."""
        old_df = self._make_ohlcv(5, start="2024-01-01")
        new_df = self._make_ohlcv(3, start="2024-01-01 05:00:00")  # 3 bars after old

        mock_store = MagicMock()
        mock_store.read.return_value = old_df

        from src.core.data_provider import DataProvider

        dp = DataProvider.__new__(DataProvider)
        dp._store = lambda: mock_store  # type: ignore[assignment]

        with (
            patch.object(dp, "_fetch_from_api_range", return_value=new_df),
            patch.object(dp, "_tf_key", return_value="1h"),
            patch.object(dp, "_polygon_plan", return_value=("hour", 1, 3600, 3600)),
            patch("time.time", return_value=old_df.index.max().timestamp() + 7200),
        ):
            dp._refresh_historical_tail("AAPL", "1 hour")

        mock_store.upsert_bars.assert_called_once()
        upserted_df: pd.DataFrame = mock_store.upsert_bars.call_args[0][2]

        # Must be the new bars only — not the full combined frame
        assert len(upserted_df) == len(new_df)
        assert list(upserted_df.index) == list(new_df.index)
