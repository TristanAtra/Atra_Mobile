"""
src/routers/backtest.py
Backtest endpoints: sync, async, preload, and result polling.
"""

import logging
import threading
import time
import uuid
from typing import Any

from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import JSONResponse

from src.core.backtest_service import run_legacy_backtest, run_multi_indicator_backtest
from src.core.dependencies import shared_data_provider
from src.models.schemas import BacktestRequest, BacktestResult

logger = logging.getLogger(__name__)

router = APIRouter()

# Async backtest job store: job_id -> { status, result?, error?, created_at }
_backtest_jobs: dict[str, dict[str, Any]] = {}
_backtest_jobs_lock = threading.Lock()
_BACKTEST_JOB_TTL_SEC = 3600  # Expire completed/failed jobs after 1 hour


@router.post("/backtest", response_model=BacktestResult)
def run_backtest(request: dict[str, Any] = Body(...)):
    """
    Backtest endpoint supporting both old and new formats.

    Old format: BacktestRequest with 'strategy' field
    New format: MultiIndicatorBacktestParams with 'indicators' and 'entry_rules' fields
    """
    req_data = request

    # Detect format: new format has 'indicators' and 'entry_rules' fields
    if "indicators" in req_data and "entry_rules" in req_data:
        return run_multi_indicator_backtest(req_data)
    else:
        # Old format - convert to BacktestRequest if needed
        legacy_request = BacktestRequest(**req_data)
        return run_legacy_backtest(legacy_request)


@router.post("/backtest/preload")
def backtest_preload(request: dict[str, Any] = Body(...)):
    """
    Warm the historical_data store for a symbol/timeframe so the next backtest/request is served from disk.
    Accepts { "symbol": str, "timeframe": str }. Ensures Parquet exists (bootstrap from API if needed) in a background thread; returns 202 Accepted.
    """
    symbol = request.get("symbol") or ""
    timeframe = request.get("timeframe") or "1h"
    if not symbol:
        raise HTTPException(400, "symbol is required")
    if len(symbol) == 6 and symbol.isalpha() and symbol.isupper():
        symbol = f"C:{symbol}"

    def _do_preload():
        try:
            shared_data_provider.fetch_data(symbol, timeframe)
            logger.info(f"Preload (historical_data) completed for {symbol} {timeframe}")
        except Exception as e:
            logger.warning(f"Preload failed for {symbol} {timeframe}: {e}")

    t = threading.Thread(target=_do_preload, daemon=True)
    t.start()
    return JSONResponse(status_code=202, content={"status": "accepted", "message": "Preload started"})


@router.post("/backtest/async")
def run_backtest_async(request: dict[str, Any] = Body(...)):
    """
    Start a backtest asynchronously. Returns job_id; poll GET /backtest/result/{job_id} for status and result.
    Same request body as POST /backtest.
    """
    job_id = str(uuid.uuid4())
    with _backtest_jobs_lock:
        _backtest_jobs[job_id] = {
            "status": "pending",
            "result": None,
            "error": None,
            "created_at": time.time(),
        }

    def _run():
        err_msg = None
        try:
            if "indicators" in request and "entry_rules" in request:
                result = run_multi_indicator_backtest(request)
            else:
                legacy_request = BacktestRequest(**request)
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
def get_backtest_result(job_id: str):
    """
    Get status and result of an async backtest. Returns { status, result?, error? }.
    Completed/failed jobs are removed after TTL to avoid unbounded growth.
    """
    with _backtest_jobs_lock:
        job = _backtest_jobs.get(job_id)
        if job and job["status"] in ("completed", "failed"):
            if (time.time() - job["created_at"]) > _BACKTEST_JOB_TTL_SEC:
                _backtest_jobs.pop(job_id, None)
                job = None
    if not job:
        raise HTTPException(404, "Job not found or expired")
    out = {"status": job["status"]}
    if job["result"] is not None:
        out["result"] = job["result"]
    if job["error"] is not None:
        out["error"] = job["error"]
    return out
