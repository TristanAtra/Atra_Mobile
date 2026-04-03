"""
tests/test_security.py
Tests for security hardening: input validation, path traversal prevention,
rate-limiter fail-closed, and auth middleware edge cases.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.core.validation import safe_path_within, validate_symbol, validate_timeframe

# ---------------------------------------------------------------------------
# validate_symbol
# ---------------------------------------------------------------------------


class TestValidateSymbol:
    def test_normal_stock(self) -> None:
        assert validate_symbol("AAPL") == "AAPL"

    def test_forex_with_prefix(self) -> None:
        assert validate_symbol("C:USDJPY") == "C:USDJPY"

    def test_crypto_with_prefix(self) -> None:
        assert validate_symbol("X:BTCUSD") == "X:BTCUSD"

    def test_share_class_dot(self) -> None:
        assert validate_symbol("BRK.B") == "BRK.B"

    def test_whitespace_stripped(self) -> None:
        assert validate_symbol("  AAPL  ") == "AAPL"

    def test_rejects_empty(self) -> None:
        with pytest.raises(ValueError, match="must not be empty"):
            validate_symbol("")

    def test_rejects_dotdot(self) -> None:
        with pytest.raises(ValueError, match="Invalid symbol"):
            validate_symbol("..")

    def test_rejects_path_traversal(self) -> None:
        with pytest.raises(ValueError, match="Invalid symbol"):
            validate_symbol("../../etc/passwd")

    def test_rejects_slash(self) -> None:
        with pytest.raises(ValueError, match="Invalid symbol"):
            validate_symbol("AAPL/../../etc")

    def test_rejects_too_long(self) -> None:
        with pytest.raises(ValueError, match="Invalid symbol"):
            validate_symbol("A" * 31)

    def test_rejects_special_chars(self) -> None:
        with pytest.raises(ValueError, match="Invalid symbol"):
            validate_symbol("AAPL;DROP TABLE")


# ---------------------------------------------------------------------------
# validate_timeframe
# ---------------------------------------------------------------------------


class TestValidateTimeframe:
    @pytest.mark.parametrize("tf", ["1m", "5m", "15m", "30m", "1h", "4h", "1d", "1w"])
    def test_valid_timeframes(self, tf: str) -> None:
        assert validate_timeframe(tf) == tf

    def test_case_insensitive(self) -> None:
        assert validate_timeframe("1H") == "1h"

    def test_strips_whitespace(self) -> None:
        assert validate_timeframe("  1d  ") == "1d"

    def test_rejects_invalid(self) -> None:
        with pytest.raises(ValueError, match="Invalid timeframe"):
            validate_timeframe("2h")

    def test_rejects_path_traversal(self) -> None:
        with pytest.raises(ValueError, match="Invalid timeframe"):
            validate_timeframe("../../etc/passwd")

    def test_rejects_arbitrary_string(self) -> None:
        with pytest.raises(ValueError, match="Invalid timeframe"):
            validate_timeframe("1 hour")


# ---------------------------------------------------------------------------
# safe_path_within
# ---------------------------------------------------------------------------


class TestSafePathWithin:
    def test_normal_path(self, tmp_path: Path) -> None:
        result = safe_path_within(tmp_path, "AAPL", "1h.parquet")
        assert str(result).startswith(str(tmp_path.resolve()))

    def test_rejects_dotdot(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="escapes base"):
            safe_path_within(tmp_path, "..", "1h.parquet")

    def test_rejects_nested_traversal(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="escapes base"):
            safe_path_within(tmp_path, "AAPL", "../../etc/passwd")


# ---------------------------------------------------------------------------
# historical_store_file — path traversal blocked
# ---------------------------------------------------------------------------


class TestHistoricalStoreFilePathTraversal:
    @patch("src.core.historical_store_file._get_base_dir")
    def test_dotdot_symbol_rejected(self, mock_base: MagicMock, tmp_path: Path) -> None:
        mock_base.return_value = tmp_path
        from src.core.historical_store_file import _path

        with pytest.raises(ValueError):
            _path("..", "1h")

    @patch("src.core.historical_store_file._get_base_dir")
    def test_traversal_timeframe_rejected(self, mock_base: MagicMock, tmp_path: Path) -> None:
        mock_base.return_value = tmp_path
        from src.core.historical_store_file import _path

        with pytest.raises(ValueError):
            _path("AAPL", "../../etc/passwd")

    @patch("src.core.historical_store_file._get_base_dir")
    def test_valid_path_works(self, mock_base: MagicMock, tmp_path: Path) -> None:
        mock_base.return_value = tmp_path
        from src.core.historical_store_file import _path

        result = _path("AAPL", "1h")
        assert result is not None
        assert str(result).startswith(str(tmp_path.resolve()))
        assert result.name == "1h.parquet"


# ---------------------------------------------------------------------------
# data_cache — path traversal blocked
# ---------------------------------------------------------------------------


class TestDataCachePathTraversal:
    def test_traversal_in_timeframe_rejected(self) -> None:
        from src.core.data_cache import DataCacheManager

        mgr = DataCacheManager.__new__(DataCacheManager)
        mgr._cache_dir = Path("/tmp/test_cache")
        mgr._initialized = True

        with pytest.raises(ValueError):
            mgr._get_cache_key("AAPL", "../../etc/passwd")

    def test_valid_key_works(self) -> None:
        from src.core.data_cache import DataCacheManager

        mgr = DataCacheManager.__new__(DataCacheManager)
        mgr._cache_dir = Path("/tmp/test_cache")
        mgr._initialized = True

        key = mgr._get_cache_key("C:USDJPY", "1h")
        assert key == "C_USDJPY_1h"
        assert ".." not in key
        assert "/" not in key


# ---------------------------------------------------------------------------
# rate_limit — fail-closed
# ---------------------------------------------------------------------------


class TestRateLimitFailClosed:
    def test_redis_failure_blocks_request(self) -> None:
        from src.middleware.rate_limit import GlobalRateLimitMiddleware

        mock_redis = MagicMock()
        mock_redis.incr.side_effect = ConnectionError("Redis down")

        mw = GlobalRateLimitMiddleware.__new__(GlobalRateLimitMiddleware)
        mw._redis_client = mock_redis

        with patch("src.middleware.rate_limit.settings") as mock_settings:
            mock_settings.RATE_LIMIT_ENABLED = True
            mock_settings.REDIS_ENABLED = True
            mock_settings.RATE_LIMIT_GLOBAL_PER_MINUTE = 500
            mock_settings.REDIS_KEY_PREFIX = "test"

            import asyncio

            mock_request = MagicMock()
            mock_request.url.path = "/backtest"

            async def mock_call_next(req):
                return MagicMock(status_code=200)

            async def run_test():
                response = await mw.dispatch(mock_request, mock_call_next)
                return response

            response = asyncio.get_event_loop().run_until_complete(run_test())
            assert response.status_code == 429


# ---------------------------------------------------------------------------
# backtest IDOR — user_id enforcement
# ---------------------------------------------------------------------------


class TestBacktestIDOR:
    def test_job_stores_user_id(self) -> None:
        from src.routers.backtest import _backtest_jobs, _backtest_jobs_lock

        with _backtest_jobs_lock:
            _backtest_jobs["test-job-idor"] = {
                "status": "completed",
                "result": {"total_trades": 0},
                "error": None,
                "created_at": __import__("time").time(),
                "user_id": "user-abc-123",
            }

        mock_request = MagicMock()
        mock_request.state.user_id = "user-xyz-456"

        from fastapi import HTTPException as FastAPIHTTPException

        from src.routers.backtest import get_backtest_result

        with pytest.raises(FastAPIHTTPException) as exc_info:
            get_backtest_result("test-job-idor", mock_request)
        assert exc_info.value.status_code == 403

        with _backtest_jobs_lock:
            _backtest_jobs.pop("test-job-idor", None)

    def test_owner_can_access(self) -> None:
        from src.routers.backtest import _backtest_jobs, _backtest_jobs_lock

        with _backtest_jobs_lock:
            _backtest_jobs["test-job-owner"] = {
                "status": "completed",
                "result": {"total_trades": 5},
                "error": None,
                "created_at": __import__("time").time(),
                "user_id": "user-abc-123",
            }

        mock_request = MagicMock()
        mock_request.state.user_id = "user-abc-123"

        from src.routers.backtest import get_backtest_result

        result = get_backtest_result("test-job-owner", mock_request)
        assert result["status"] == "completed"
        assert result["result"]["total_trades"] == 5

        with _backtest_jobs_lock:
            _backtest_jobs.pop("test-job-owner", None)


# ---------------------------------------------------------------------------
# backtest input validation — Pydantic enforcement
# ---------------------------------------------------------------------------


class TestBacktestInputValidation:
    def test_multi_indicator_validates_through_pydantic(self) -> None:
        from pydantic import ValidationError

        from src.models.schemas import MultiIndicatorBacktestParams

        with pytest.raises(ValidationError):
            MultiIndicatorBacktestParams(
                symbol="AAPL",
                timeframe="1h",
                asset_class="forex",
                initial_capital=-100,
                indicators=[],
                entry_rules={"long": {"conditions": [], "logic": "AND"}, "short": {"conditions": [], "logic": "AND"}},
                exit_rules={},
            )

    def test_multi_indicator_accepts_strategy_lab_indicator_types(self) -> None:
        """Pydantic allows all indicator types used by Strategy Lab (frontend parity)."""
        from src.models.schemas import MultiIndicatorBacktestParams

        m = MultiIndicatorBacktestParams(
            symbol="AAPL",
            timeframe="1d",
            asset_class="stock",
            initial_capital=10000.0,
            indicators=[
                {"id": "e1", "type": "ema", "label": "EMA", "params": {"fast_period": 12, "slow_period": 26}},
                {"id": "d1", "type": "donchian", "label": "DC", "params": {"dc_period": 20}},
            ],
            entry_rules={
                "long": {
                    "conditions": [{"id": "c1", "indicatorId": "e1", "condition": "ema_cross_up"}],
                    "logic": "AND",
                },
                "short": {"conditions": [], "logic": "AND"},
            },
            exit_rules={
                "opposite_signal": True,
                "signal_exit_long": {
                    "conditions": [{"id": "x1", "indicatorId": "e1", "condition": "ema_cross_down"}],
                    "logic": "OR",
                },
            },
        )
        assert m.indicators[0].type == "ema"
        assert m.exit_rules.signal_exit_long is not None

    def test_backtest_request_rejects_negative_balance(self) -> None:
        from pydantic import ValidationError

        from src.models.schemas import BacktestRequest

        with pytest.raises(ValidationError):
            BacktestRequest(symbol="AAPL", timeframe="1h", initial_balance=-500)

    def test_backtest_request_ignores_extra_fields(self) -> None:
        from src.models.schemas import BacktestRequest

        req = BacktestRequest(symbol="AAPL", timeframe="1h", unknown_field="hacked")
        assert not hasattr(req, "unknown_field")


# ---------------------------------------------------------------------------
# AI error leakage — generic messages only
# ---------------------------------------------------------------------------


class TestAIErrorLeakage:
    def test_llm_client_error_not_exposed(self) -> None:
        from unittest.mock import patch as mock_patch

        from fastapi.testclient import TestClient

        from api import app

        client = TestClient(app, raise_server_exceptions=False)

        with mock_patch("src.routers.ai.settings") as mock_settings:
            mock_settings.AI_ENABLED = True

            with mock_patch("src.routers.ai.create_llm_client") as mock_create:
                mock_create.side_effect = ValueError("OPENAI_API_KEY is not set. Configure it in .env.local")

                response = client.post(
                    "/ai/analyze",
                    json={"symbol": "AAPL", "timeframe": "1d"},
                    headers={"Authorization": "Bearer fake"},
                )

                if response.status_code == 503:
                    body = response.json()
                    assert "OPENAI_API_KEY" not in body.get("detail", "")
                    assert ".env.local" not in body.get("detail", "")
                    assert body["detail"] == "AI service is not configured"

    def test_ai_ask_off_topic_returns_polite_guidance(self) -> None:
        from unittest.mock import patch as mock_patch

        from fastapi.testclient import TestClient

        from api import app

        client = TestClient(app, raise_server_exceptions=False)

        with mock_patch("src.routers.ai.settings") as mock_settings:
            mock_settings.AI_ENABLED = True

            with mock_patch("src.routers.ai.create_llm_client") as mock_create:
                fake_llm = MagicMock()
                fake_llm.chat.return_value = "NO"
                mock_create.return_value = fake_llm

                with mock_patch("src.middleware.auth._decode_jwt", return_value={"sub": "user-1"}):
                    response = client.post(
                        "/ai/ask",
                        json={"symbol": "AAPL", "timeframe": "1d", "question": "Tell me a joke"},
                        headers={"Authorization": "Bearer fake"},
                    )

                assert response.status_code == 400
                detail = response.json().get("detail", "")
                assert "I can only help with financial markets and trading topics" in detail

    def test_ai_agent_off_topic_returns_polite_guidance(self) -> None:
        from unittest.mock import patch as mock_patch

        from fastapi.testclient import TestClient

        from api import app

        client = TestClient(app, raise_server_exceptions=False)

        with mock_patch("src.routers.ai.settings") as mock_settings:
            mock_settings.AI_ENABLED = True

            with mock_patch("src.routers.ai.create_llm_client") as mock_create:
                fake_llm = MagicMock()
                fake_llm.chat.return_value = "NO"
                mock_create.return_value = fake_llm

                with mock_patch("src.middleware.auth._decode_jwt", return_value={"sub": "user-1"}):
                    response = client.post(
                        "/ai/agent",
                        json={"symbol": "AAPL", "timeframe": "1d", "goal": "Who won the football game?"},
                        headers={"Authorization": "Bearer fake"},
                    )

                assert response.status_code == 200
                body = response.json()
                assert "I can only help with financial markets and trading topics" in body.get("response", "")
                assert body.get("iterations") == 0


# ---------------------------------------------------------------------------
# security headers — CSP present
# ---------------------------------------------------------------------------


class TestSecurityHeaders:
    def test_csp_header_present(self) -> None:
        from fastapi.testclient import TestClient

        from api import app

        client = TestClient(app, raise_server_exceptions=False)
        response = client.get("/")
        assert "Content-Security-Policy" in response.headers
        assert "default-src 'none'" in response.headers["Content-Security-Policy"]
