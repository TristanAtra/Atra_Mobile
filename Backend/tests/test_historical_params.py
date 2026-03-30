"""
Tests for historical strategy parameters (Supabase + GET /historical-params/...).
"""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from postgrest.exceptions import APIError


class TestFetchHistoricalStrategyParameters:
    def test_queries_like_on_ticker_only(self) -> None:
        from src.core.historical_params import fetch_historical_strategy_parameters

        mock_result = SimpleNamespace(
            data=[
                {
                    "ticker": "AAPL_1hour_MA",
                    "best_strategy": "MA",
                    "total_return": 1.5,
                    "sharpe_ratio": 0.8,
                    "max_drawdown": -0.1,
                    "parameters": {"fast_period": 5},
                    "last_updated": "2024-01-01T00:00:00+00:00",
                    "timeframe": "1hour",
                    "bars_tested": 1000,
                    "data_start": "2023-01-01T00:00:00+00:00",
                    "data_end": "2024-01-01T00:00:00+00:00",
                }
            ]
        )
        mock_like = MagicMock()
        mock_like.execute.return_value = mock_result
        mock_select = MagicMock()
        mock_select.like.return_value = mock_like
        mock_table = MagicMock()
        mock_table.select.return_value = mock_select

        mock_client = MagicMock()
        mock_client.table.return_value = mock_table

        rows = fetch_historical_strategy_parameters("AAPL", "1hour", mock_client)

        mock_client.table.assert_called_once_with("optimal_strategies")
        mock_table.select.assert_called_once_with("*")
        mock_select.like.assert_called_once_with("ticker", "AAPL\\_1hour\\_%")
        assert len(rows) == 1
        assert rows[0]["ticker"] == "AAPL_1hour_MA"

    def test_chart_timeframe_1h_maps_to_1hour_ticker_prefix(self) -> None:
        """UI sends 1h; optimal_strategies tickers use 1hour (e.g. AAPL_1hour_MA)."""
        from src.core.historical_params import fetch_historical_strategy_parameters

        mock_result = SimpleNamespace(data=[])
        mock_like = MagicMock()
        mock_like.execute.return_value = mock_result
        mock_select = MagicMock()
        mock_select.like.return_value = mock_like
        mock_table = MagicMock()
        mock_table.select.return_value = mock_select
        mock_client = MagicMock()
        mock_client.table.return_value = mock_table

        fetch_historical_strategy_parameters("AAPL", "1h", mock_client)

        mock_select.like.assert_called_once_with("ticker", "AAPL\\_1hour\\_%")

    def test_returns_empty_list_when_no_rows(self) -> None:
        from src.core.historical_params import fetch_historical_strategy_parameters

        mock_result = SimpleNamespace(data=[])
        mock_like = MagicMock()
        mock_like.execute.return_value = mock_result
        mock_select = MagicMock()
        mock_select.like.return_value = mock_like
        mock_table = MagicMock()
        mock_table.select.return_value = mock_select
        mock_client = MagicMock()
        mock_client.table.return_value = mock_table

        rows = fetch_historical_strategy_parameters("ZZZZ", "1hour", mock_client)
        assert rows == []

    def test_returns_empty_when_data_is_none(self) -> None:
        from src.core.historical_params import fetch_historical_strategy_parameters

        mock_result = SimpleNamespace(data=None)
        mock_like = MagicMock()
        mock_like.execute.return_value = mock_result
        mock_select = MagicMock()
        mock_select.like.return_value = mock_like
        mock_table = MagicMock()
        mock_table.select.return_value = mock_select
        mock_client = MagicMock()
        mock_client.table.return_value = mock_table

        rows = fetch_historical_strategy_parameters("AAPL", "15min", mock_client)
        assert rows == []

    def test_escapes_percent_underscore_in_symbol_and_timeframe(self) -> None:
        from src.core.historical_params import fetch_historical_strategy_parameters

        mock_result = SimpleNamespace(data=[])
        mock_like = MagicMock()
        mock_like.execute.return_value = mock_result
        mock_select = MagicMock()
        mock_select.like.return_value = mock_like
        mock_table = MagicMock()
        mock_table.select.return_value = mock_select
        mock_client = MagicMock()
        mock_client.table.return_value = mock_table

        fetch_historical_strategy_parameters("BRK_B", "1_hour", mock_client)
        mock_select.like.assert_called_once_with(
            "ticker",
            "BRK\\_B\\_1\\_hour\\_%",
        )

    def test_propagates_api_error_after_logging(self) -> None:
        from src.core.historical_params import fetch_historical_strategy_parameters

        mock_like = MagicMock()
        mock_like.execute.side_effect = APIError({"message": "bad request"})
        mock_select = MagicMock()
        mock_select.like.return_value = mock_like
        mock_table = MagicMock()
        mock_table.select.return_value = mock_select
        mock_client = MagicMock()
        mock_client.table.return_value = mock_table

        with pytest.raises(APIError):
            fetch_historical_strategy_parameters("AAPL", "1hour", mock_client)


class TestHistoricalParamsEndpoint:
    def _sample_row(self) -> dict:
        return {
            "ticker": "AAPL_1hour_MA",
            "best_strategy": "MA",
            "total_return": 0.12,
            "sharpe_ratio": 1.1,
            "max_drawdown": -0.05,
            "parameters": {"fast_period": 5, "slow_period": 30, "signal_period": None},
            "last_updated": datetime(2024, 6, 1, 12, 0, 0, tzinfo=UTC),
            "timeframe": "1hour",
            "bars_tested": 5000,
            "data_start": datetime(2020, 1, 1, tzinfo=UTC),
            "data_end": datetime(2024, 5, 31, tzinfo=UTC),
        }

    def test_returns_records_on_success(self) -> None:
        from src.routers.historical_params import router

        app = FastAPI()
        app.include_router(router)

        row = self._sample_row()

        with patch(
            "src.routers.historical_params.fetch_historical_strategy_parameters",
            return_value=[row],
        ):
            client = TestClient(app)
            response = client.get("/historical-params/AAPL/1hour")

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["ticker"] == "AAPL_1hour_MA"
        assert data[0]["best_strategy"] == "MA"
        assert data[0]["parameters"]["fast_period"] == 5

    def test_returns_empty_list_when_no_records(self) -> None:
        from src.routers.historical_params import router

        app = FastAPI()
        app.include_router(router)

        with patch(
            "src.routers.historical_params.fetch_historical_strategy_parameters",
            return_value=[],
        ):
            client = TestClient(app)
            response = client.get("/historical-params/UNKNOWN/1hour")

        assert response.status_code == 200
        assert response.json() == []

    def test_returns_503_when_supabase_unavailable(self) -> None:
        import src.routers.historical_params as hp_module
        from src.routers.historical_params import router

        app = FastAPI()
        app.include_router(router)

        with patch.object(hp_module, "_supabase_client", None):
            client = TestClient(app)
            response = client.get("/historical-params/AAPL/1hour")

        assert response.status_code == 503

    def test_returns_500_on_api_error(self) -> None:
        from src.routers.historical_params import router

        app = FastAPI()
        app.include_router(router)

        with patch(
            "src.routers.historical_params.fetch_historical_strategy_parameters",
            side_effect=APIError({"message": "server error"}),
        ):
            client = TestClient(app)
            response = client.get("/historical-params/AAPL/1hour")

        assert response.status_code == 500
