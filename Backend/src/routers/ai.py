"""
src/routers/ai.py
AI chart analysis and agent endpoints.
"""

import logging
import threading

import openai
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from config import settings
from src.core.ai.analyst import (
    QuestionRejectedError,
    analyze_chart,
    ask_chart_question,
    generate_full_analysis,
    generate_greeting,
    is_finance_related_question,
    out_of_scope_message,
    run_agent,
)
from src.core.ai.llm_client import create_llm_client, create_reasoning_llm_client
from src.core.ai.question_logger import log_ai_question
from src.models.ai_schemas import AgentModelMode, AgentRequest, AgentResponse
from src.models.user_profile import UserProfile

logger = logging.getLogger(__name__)

router = APIRouter()


# ---------------------------------------------------------------------------
# Supabase client (for question logging and feedback)
# ---------------------------------------------------------------------------


def _init_supabase_client():
    """Initialize Supabase client for AI question logging."""
    url = getattr(settings, "SUPABASE_URL", "") or ""
    key = getattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "") or ""
    if not url or not key:
        logger.warning("AI question logging disabled: SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY not set")
        return None
    try:
        from supabase import create_client

        client = create_client(url, key)
        logger.info("AI question logging Supabase client initialized (URL=%s...)", url[:30])
        return client
    except Exception as exc:
        logger.warning("Supabase client not available for AI logging: %s", exc)
        return None


_supabase_client = _init_supabase_client()


# ---------------------------------------------------------------------------
# /ai/analyze
# ---------------------------------------------------------------------------


class AnalyzeChartRequest(BaseModel):
    symbol: str
    timeframe: str = "1d"


class AnalyzeChartResponse(BaseModel):
    symbol: str
    timeframe: str
    analysis: str


@router.post("/ai/analyze", response_model=AnalyzeChartResponse)
def ai_analyze_chart(request: AnalyzeChartRequest) -> AnalyzeChartResponse:
    if not settings.AI_ENABLED:
        raise HTTPException(
            status_code=503,
            detail="AI analysis is not enabled on this server",
        )

    try:
        llm = create_llm_client()
    except ValueError as exc:
        logger.error("Failed to create LLM client: %s", exc)
        raise HTTPException(status_code=503, detail="AI service is not configured") from exc

    try:
        analysis = analyze_chart(request.symbol, request.timeframe, llm)
    except ValueError as exc:
        logger.warning("AI analyze ValueError: %s", exc)
        raise HTTPException(status_code=404, detail="No data found for the requested symbol") from exc
    except (
        openai.APIConnectionError,
        openai.RateLimitError,
        openai.APIError,
    ) as exc:
        logger.error("LLM API error during analysis: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="AI service temporarily unavailable",
        ) from exc

    return AnalyzeChartResponse(
        symbol=request.symbol,
        timeframe=request.timeframe,
        analysis=analysis,
    )


# ---------------------------------------------------------------------------
# /ai/ask
# ---------------------------------------------------------------------------


class _ConversationTurn(BaseModel):
    role: str
    content: str


class AskChartRequest(BaseModel):
    symbol: str
    timeframe: str = "1d"
    question: str = Field(..., min_length=5, max_length=500)
    user_profile: UserProfile | None = None
    conversation_history: list[_ConversationTurn] = Field(
        default_factory=list,
        description="Prior user/assistant turns for multi-turn Q&A context (max 10 kept).",
    )


class AskChartResponse(BaseModel):
    symbol: str
    timeframe: str
    question: str
    answer: str
    log_id: str | None = None


@router.post("/ai/ask", response_model=AskChartResponse)
def ai_ask_chart(request: AskChartRequest, http_request: Request) -> AskChartResponse:
    if not settings.AI_ENABLED:
        raise HTTPException(
            status_code=503,
            detail="AI analysis is not enabled on this server",
        )

    try:
        llm = create_llm_client()
    except ValueError as exc:
        logger.error("Failed to create LLM client: %s", exc)
        raise HTTPException(status_code=503, detail="AI service is not configured") from exc

    history = [{"role": t.role, "content": t.content} for t in request.conversation_history]

    try:
        answer = ask_chart_question(
            request.symbol,
            request.timeframe,
            request.question,
            llm,
            request.user_profile,
            conversation_history=history if history else None,
        )
    except QuestionRejectedError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        logger.warning("AI ask ValueError: %s", exc)
        raise HTTPException(status_code=404, detail="No data found for the requested symbol") from exc
    except (
        openai.APIConnectionError,
        openai.RateLimitError,
        openai.APIError,
    ) as exc:
        logger.error("LLM API error during Q&A: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="AI service temporarily unavailable",
        ) from exc

    user_id: str | None = getattr(http_request.state, "user_id", None)
    log_id: str | None = None
    if user_id and _supabase_client is not None:
        log_id = _fire_and_forget_log(
            user_id=user_id,
            question=request.question,
            symbol=request.symbol,
            timeframe=request.timeframe,
            endpoint="/ai/ask",
        )

    return AskChartResponse(
        symbol=request.symbol,
        timeframe=request.timeframe,
        question=request.question,
        answer=answer,
        log_id=log_id,
    )


# ---------------------------------------------------------------------------
# /ai/full-analysis
# ---------------------------------------------------------------------------


class FullAnalysisRequest(BaseModel):
    symbol: str
    timeframe: str = "1d"
    user_profile: UserProfile | None = None
    model_mode: AgentModelMode = Field(
        default="standard",
        description='LLM stack: "standard" (OpenAI) or "reasoning" (xAI Grok API).',
    )


class FullAnalysisResponse(BaseModel):
    symbol: str
    timeframe: str
    analysis: str


@router.post("/ai/full-analysis", response_model=FullAnalysisResponse)
def ai_full_analysis(request: FullAnalysisRequest, http_request: Request) -> FullAnalysisResponse:
    """Generate a structured full analysis report (standard: six sections; reasoning: eight)."""
    if not settings.AI_ENABLED:
        raise HTTPException(
            status_code=503,
            detail="AI analysis is not enabled on this server",
        )

    if request.model_mode == "reasoning":
        if not settings.XAI_API_KEY:
            raise HTTPException(
                status_code=400,
                detail="Reasoning mode is not configured: set XAI_API_KEY on the server.",
            )
        if not settings.AI_REASONING_MODEL:
            raise HTTPException(
                status_code=400,
                detail="Reasoning mode is not configured: set AI_REASONING_MODEL on the server.",
            )

    try:
        llm = create_reasoning_llm_client() if request.model_mode == "reasoning" else create_llm_client()
    except ValueError as exc:
        logger.error("Failed to create LLM client: %s", exc)
        raise HTTPException(status_code=503, detail="AI service is not configured") from exc

    try:
        analysis = generate_full_analysis(
            request.symbol, request.timeframe, llm, request.user_profile, request.model_mode
        )
    except ValueError as exc:
        logger.warning("Full analysis ValueError: %s", exc)
        raise HTTPException(status_code=404, detail="No data found for the requested symbol") from exc
    except (
        openai.APIConnectionError,
        openai.RateLimitError,
        openai.APIError,
    ) as exc:
        logger.error("LLM API error during full analysis: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="AI service temporarily unavailable",
        ) from exc

    user_id: str | None = getattr(http_request.state, "user_id", None)
    if user_id and _supabase_client is not None:
        _fire_and_forget_log(
            user_id=user_id,
            question=f"Full analysis for {request.symbol} ({request.timeframe})",
            symbol=request.symbol,
            timeframe=request.timeframe,
            endpoint="/ai/full-analysis",
        )

    return FullAnalysisResponse(
        symbol=request.symbol,
        timeframe=request.timeframe,
        analysis=analysis,
    )


# ---------------------------------------------------------------------------
# /ai/agent
# ---------------------------------------------------------------------------


@router.post("/ai/agent", response_model=AgentResponse)
def ai_agent(request: AgentRequest, http_request: Request) -> AgentResponse:
    """AI agent that can analyze markets, run backtests, and suggest strategies."""
    if not settings.AI_ENABLED:
        raise HTTPException(
            status_code=503,
            detail="AI analysis is not enabled on this server",
        )

    try:
        llm = create_llm_client()
    except ValueError as exc:
        logger.error("Failed to create LLM client for scope check: %s", exc)
        raise HTTPException(status_code=503, detail="AI service is not configured") from exc

    history = [msg.model_dump() for msg in request.conversation_history] if request.conversation_history else None

    try:
        in_scope = is_finance_related_question(request.goal, llm, history=history)
    except (
        openai.APIConnectionError,
        openai.RateLimitError,
        openai.APIError,
    ) as exc:
        logger.error("LLM API error during agent scope classification: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="AI service temporarily unavailable",
        ) from exc

    if not in_scope:
        return AgentResponse(
            symbol=request.symbol,
            timeframe=request.timeframe,
            response=out_of_scope_message(),
            tool_calls_made=[],
            backtest_results=[],
            iterations=0,
        )

    if request.model_mode == "reasoning":
        if not settings.XAI_API_KEY:
            raise HTTPException(
                status_code=400,
                detail="Reasoning mode is not configured: set XAI_API_KEY or GROK_API_KEY on the server.",
            )
        if not settings.AI_REASONING_MODEL:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Reasoning mode is not configured: set AI_REASONING_MODEL on the server "
                    "(legacy: GROK_REASONING_MODEL)."
                ),
            )

    try:
        result = run_agent(
            symbol=request.symbol,
            timeframe=request.timeframe,
            goal=request.goal,
            conversation_history=history,
            profile=request.user_profile,
            model_mode=request.model_mode,
        )
    except ValueError as exc:
        logger.error("Agent setup error: %s", exc)
        raise HTTPException(status_code=503, detail="AI service is not configured") from exc
    except (
        openai.AuthenticationError,
        openai.APIConnectionError,
        openai.RateLimitError,
        openai.APIError,
    ) as exc:
        logger.error("LLM API error during agent execution: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="AI service temporarily unavailable",
        ) from exc

    user_id: str | None = getattr(http_request.state, "user_id", None)
    if user_id and _supabase_client is not None:
        log_id = _fire_and_forget_log(
            user_id=user_id,
            question=request.goal,
            symbol=request.symbol,
            timeframe=request.timeframe,
            endpoint="/ai/agent",
            market_context={"model_mode": request.model_mode},
        )
        result.log_id = log_id

    return result


# ---------------------------------------------------------------------------
# /ai/greeting
# ---------------------------------------------------------------------------


class GreetingRequest(BaseModel):
    watchlist_symbols: list[str] = Field(..., min_length=1, max_length=10)
    timeframe: str = "1d"
    user_profile: UserProfile | None = None


class GreetingResponse(BaseModel):
    greeting: str
    symbols_scanned: list[str]


@router.post("/ai/greeting", response_model=GreetingResponse)
def ai_greeting(request: GreetingRequest) -> GreetingResponse:
    """Generate a brief market greeting for the user's watchlist."""
    if not settings.AI_ENABLED:
        raise HTTPException(status_code=503, detail="AI features are disabled")

    try:
        llm = create_llm_client()
    except ValueError as exc:
        raise HTTPException(status_code=503, detail="AI service is not configured") from exc

    try:
        greeting_text = generate_greeting(
            watchlist_symbols=request.watchlist_symbols,
            timeframe=request.timeframe,
            llm=llm,
            profile=request.user_profile,
        )
    except (
        openai.APIConnectionError,
        openai.RateLimitError,
        openai.APIError,
    ) as exc:
        logger.error("LLM API error during greeting generation: %s", exc)
        raise HTTPException(status_code=502, detail="AI service temporarily unavailable") from exc
    except Exception as exc:
        logger.exception("Greeting generation failed: %s", exc)
        raise HTTPException(status_code=502, detail="Failed to generate greeting") from exc

    return GreetingResponse(
        greeting=greeting_text,
        symbols_scanned=request.watchlist_symbols,
    )


# ---------------------------------------------------------------------------
# /ai/feedback
# ---------------------------------------------------------------------------


class FeedbackRequest(BaseModel):
    log_id: str
    rating: bool


@router.post("/ai/feedback", status_code=204)
def ai_feedback(request: FeedbackRequest, http_request: Request) -> Response:
    """Record a thumbs-up or thumbs-down rating for a logged AI interaction."""
    if _supabase_client is None:
        raise HTTPException(status_code=503, detail="Logging service is not configured")

    user_id: str | None = getattr(http_request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        result = (
            _supabase_client.table("ai_question_log")
            .update({"thumbs_up": request.rating})
            .eq("id", request.log_id)
            .eq("user_id", user_id)
            .execute()
        )
        updated = result.data
        if not updated or (isinstance(updated, list) and len(updated) == 0):
            raise HTTPException(status_code=404, detail="Log entry not found")
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Failed to update feedback for log_id=%s: %s", request.log_id, exc)
        raise HTTPException(status_code=500, detail="Failed to record feedback") from exc

    return Response(status_code=204)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _fire_and_forget_log(
    user_id: str,
    question: str,
    symbol: str,
    timeframe: str,
    endpoint: str,
    market_context: dict | None = None,
) -> str | None:
    """Log the question synchronously in a background thread and return log_id.

    Uses a thread so the HTTP response is not delayed by the Supabase round-trip.
    The return value is the log_id *if* it can be determined synchronously, but
    since we run in a thread we cannot await the result. Instead we call this
    synchronously (blocking) to get the id, but cap the call duration via the
    Supabase client's own timeout.
    """
    result_holder: list[str | None] = [None]

    def _run() -> None:
        result_holder[0] = log_ai_question(
            supabase_client=_supabase_client,
            user_id=user_id,
            question=question,
            symbol=symbol,
            timeframe=timeframe,
            endpoint=endpoint,
            market_context=market_context,
        )

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    t.join(timeout=5.0)
    return result_holder[0]
