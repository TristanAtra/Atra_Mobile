"""
src/routers/ai.py
AI chart analysis and agent endpoints.
"""

import logging

import openai
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from config import settings
from src.core.ai.analyst import (
    QuestionRejectedError,
    analyze_chart,
    ask_chart_question,
    is_finance_related_question,
    out_of_scope_message,
    run_agent,
)
from src.core.ai.llm_client import create_llm_client
from src.models.ai_schemas import AgentRequest, AgentResponse

logger = logging.getLogger(__name__)

router = APIRouter()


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


class AskChartRequest(BaseModel):
    symbol: str
    timeframe: str = "1d"
    question: str = Field(..., min_length=5, max_length=500)


class AskChartResponse(BaseModel):
    symbol: str
    timeframe: str
    question: str
    answer: str


@router.post("/ai/ask", response_model=AskChartResponse)
def ai_ask_chart(request: AskChartRequest) -> AskChartResponse:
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
        answer = ask_chart_question(request.symbol, request.timeframe, request.question, llm)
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

    return AskChartResponse(
        symbol=request.symbol,
        timeframe=request.timeframe,
        question=request.question,
        answer=answer,
    )


@router.post("/ai/agent", response_model=AgentResponse)
def ai_agent(request: AgentRequest) -> AgentResponse:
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

    try:
        in_scope = is_finance_related_question(request.goal, llm)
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

    try:
        history = [msg.model_dump() for msg in request.conversation_history] if request.conversation_history else None
        return run_agent(
            symbol=request.symbol,
            timeframe=request.timeframe,
            goal=request.goal,
            conversation_history=history,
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
