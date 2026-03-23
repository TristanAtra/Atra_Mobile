"""
src/routers/backtest.py
Backtest endpoints: sync, async, preload, and result polling.
"""

import logging
import threading
import time
import uuid
from typing import Any

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError

from src.core.backtest_service import run_legacy_backtest, run_multi_indicator_backtest
from src.core.dependencies import shared_data_provider
from src.core.validation import validate_symbol
from src.models.schemas import (
    BacktestRequest,
    BacktestResult,
    MultiIndicatorBacktestParams,
)

logger = logging.getLogger(__name__)

router = APIRouter()

# Async backtest job store: job_id -> { status, result?, error?, created_at, user_id }
_backtest_jobs: dict[str, dict[str, Any]] = {}
_backtest_jobs_lock = threading.Lock()
_BACKTEST_JOB_TTL_SEC = 3600  # Expire completed/failed jobs after 1 hour


class PreloadRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=30)
    timeframe: str = "1h"


@router.post("/backtest", response_model=BacktestResult)
def run_backtest(request: dict[str, Any] = Body(...)) -> BacktestResult:
    """Backtest endpoint supporting both old and new formats.

    Old format: BacktestRequest with 'strategy' field
    New format: MultiIndicatorBacktestParams with 'indicators' and 'entry_rules' fields
    """
    req_data = request

    try:
        if "indicators" in req_data and "entry_rules" in req_data:
            validated = MultiIndicatorBacktestParams(**req_data)
            return run_multi_indicator_backtest(validated.model_dump())
        else:
            legacy_request = BacktestRequest(**req_data)
            return run_legacy_backtest(legacy_request)
    except ValidationError as exc:
        logger.warning("Backtest validation error: %s", exc.error_count())
        raise HTTPException(status_code=422, detail="Invalid request parameters") from exc


@router.post("/backtest/preload")
def backtest_preload(request: PreloadRequest) -> JSONResponse:
    """Warm the historical_data store for a symbol/timeframe."""
    try:
        symbol = validate_symbol(request.symbol)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    if len(symbol) == 6 and symbol.isalpha() and symbol.isupper():
        symbol = f"C:{symbol}"
    timeframe = request.timeframe

    def _do_preload() -> None:
        try:
            shared_data_provider.fetch_data(symbol, timeframe)
            logger.info("Preload (historical_data) completed for %s %s", symbol, timeframe)
        except Exception as e:
            logger.warning("Preload failed for %s %s: %s", symbol, timeframe, e)

    t = threading.Thread(target=_do_preload, daemon=True)
    t.start()
    return JSONResponse(status_code=202, content={"status": "accepted", "message": "Preload started"})


@router.post("/backtest/async")
def run_backtest_async(
    http_request: Request,
    request: dict[str, Any] = Body(...),
) -> JSONResponse:
    """Start a backtest asynchronously. Returns job_id; poll GET /backtest/result/{job_id}."""
    try:
        if "indicators" in request and "entry_rules" in request:
            validated = MultiIndicatorBacktestParams(**request)
            validated_data = validated.model_dump()
        else:
            validated_legacy = BacktestRequest(**request)
            validated_data = validated_legacy.model_dump()
    except ValidationError as exc:
        logger.warning("Async backtest validation error: %s", exc.error_count())
        raise HTTPException(status_code=422, detail="Invalid request parameters") from exc

    user_id: str = getattr(http_request.state, "user_id", "") or ""
    job_id = str(uuid.uuid4())

    with _backtest_jobs_lock:
        _backtest_jobs[job_id] = {
            "status": "pending",
            "result": None,
            "error": None,
            "created_at": time.time(),
            "user_id": user_id,
        }

    def _run() -> None:
        try:
            if "indicators" in validated_data and "entry_rules" in validated_data:
                result = run_multi_indicator_backtest(validated_data)
            else:
                legacy_request = BacktestRequest(**validated_data)
                result = run_legacy_backtest(legacy_request)
            with _backtest_jobs_lock:
                _backtest_jobs[job_id]["status"] = "completed"
                _backtest_jobs[job_id]["result"] = result.model_dump()
        except Exception:
            logger.exception("Async backtest %s failed", job_id)
            with _backtest_jobs_lock:
                _backtest_jobs[job_id]["status"] = "failed"
                _backtest_jobs[job_id]["error"] = "Backtest failed due to an internal error"

    threading.Thread(target=_run, daemon=True).start()
    return JSONResponse(status_code=202, content={"job_id": job_id})


@router.get("/backtest/result/{job_id}")
def get_backtest_result(job_id: str, http_request: Request) -> dict[str, Any]:
    """Get status and result of an async backtest.

    Only the user who created the job can retrieve its result.
    """
    requesting_user: str = getattr(http_request.state, "user_id", "") or ""
    with _backtest_jobs_lock:
        job = _backtest_jobs.get(job_id)
        if job and job["status"] in ("completed", "failed"):
            if (time.time() - job["created_at"]) > _BACKTEST_JOB_TTL_SEC:
                _backtest_jobs.pop(job_id, None)
                job = None
    if not job:
        raise HTTPException(404, "Job not found or expired")
    if job.get("user_id") and job["user_id"] != requesting_user:
        raise HTTPException(403, "Access denied")
    out: dict[str, Any] = {"status": job["status"]}
    if job["result"] is not None:
        out["result"] = job["result"]
    if job["error"] is not None:
        out["error"] = job["error"]
    return out
