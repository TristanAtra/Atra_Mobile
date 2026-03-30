"""
AI chart analyst orchestrator.

Fetches market data, builds structured context, and sends it to
an LLM for technical analysis.  This is the single entry point
that routers call — it wires together DataProvider, context_builder,
and LLMClient.

Also provides ``run_agent()`` for the tool-calling agent flow
(Phase 1 AI upgrade).
"""

from __future__ import annotations

import logging
from typing import Any

from src.core.ai.context_builder import prepare_market_context
from src.core.ai.executor import execute_agent
from src.core.ai.llm_client import LLMClient
from src.core.ai.prompts import (
    CLASSIFICATION_PROMPT,
    get_analysis_prompt,
    get_full_analysis_prompt,
    get_qa_prompt,
)
from src.core.dependencies import shared_data_provider, shared_news_provider
from src.models.ai_schemas import AgentModelMode, AgentResponse
from src.models.user_profile import UserProfile

logger = logging.getLogger(__name__)

_FINANCE_KEYWORDS = frozenset(
    {
        "stock",
        "stocks",
        "market",
        "markets",
        "trading",
        "trade",
        "chart",
        "price",
        "prices",
        "trend",
        "support",
        "resistance",
        "rsi",
        "macd",
        "ema",
        "sma",
        "bollinger",
        "atr",
        "backtest",
        "strategy",
        "forex",
        "crypto",
        "equity",
        "etf",
        "option",
        "options",
        "volatility",
        "volume",
        "sentiment",
        "earnings",
        "ticker",
        "portfolio",
        "risk",
        # Introductory/company questions about the current symbol are finance-related
        "company",
        "companies",
        "business",
        "sector",
        "industry",
        "revenue",
        "profit",
        "share",
        "shares",
        "dividend",
        "dividends",
        "valuation",
        "invest",
        "investing",
        "investment",
        "analyst",
        "analysts",
        "forecast",
        "guidance",
        "introduce",
        "overview",
    }
)


def classify_question(question: str, llm: LLMClient) -> bool:
    """Return True if the question is related to finance/trading.

    Uses a cheap LLM call with a strict YES/NO system prompt.
    """
    response = llm.chat(CLASSIFICATION_PROMPT, question)
    return response.strip().upper().startswith("YES")


def _contains_finance_keyword(question: str) -> bool:
    tokens = {token.strip(".,!?;:()[]{}\"'") for token in question.lower().split()}
    return any(token in _FINANCE_KEYWORDS for token in tokens)


def is_finance_related_question(question: str, llm: LLMClient | None = None) -> bool:
    """Return True when a question is in finance/trading domain.

    Uses a lightweight keyword pass first for speed. If ambiguous and *llm* is
    provided, falls back to LLM classification.
    """
    normalized = question.strip()
    if not normalized:
        return False
    if _contains_finance_keyword(normalized):
        return True
    if llm is None:
        return False
    return classify_question(normalized, llm)


def out_of_scope_message() -> str:
    """Polite guidance when the question is outside finance/trading scope."""
    return (
        "Sorry — I can only help with financial markets and trading topics.\n\n"
        "Please try a question like:\n"
        "- What is the trend for AAPL on the 1d chart?\n"
        "- What are the nearest support and resistance levels?\n"
        "- Summarize recent AAPL news with source links.\n"
        "- Compare RSI vs MA crossover backtest results."
    )


class QuestionRejectedError(ValueError):
    """Raised when a user question fails finance/trading relevance classification."""


def ask_chart_question(
    symbol: str,
    timeframe: str,
    question: str,
    llm: LLMClient,
    profile: UserProfile | None = None,
    conversation_history: list[dict[str, str]] | None = None,
) -> str:
    """Classify, build context, and answer a user question about the chart.

    Supports multi-turn conversation via ``conversation_history`` — a list of
    prior {"role": "user"|"assistant", "content": str} dicts. The market
    context is prepended to the first user message so the full chart data is
    always in scope, even when the user asks follow-up questions.

    Raises:
        QuestionRejectedError: if the question is not finance/trading related.
        ValueError: if no market data is available for the symbol/timeframe.
    """
    if not is_finance_related_question(question, llm):
        raise QuestionRejectedError(out_of_scope_message())

    df = shared_data_provider.get_data_stale_first(symbol, timeframe)

    if df is None or df.empty:
        raise ValueError(
            f"No market data available for {symbol} ({timeframe}). "
            "Verify the symbol is valid and data has been ingested."
        )

    news_articles = shared_news_provider.fetch_news(symbol)
    context = prepare_market_context(df, symbol, timeframe, news_articles=news_articles)

    logger.info(
        "AI Q&A requested: %s %s (%d bars, %d news articles, history=%d, question=%r)",
        symbol,
        timeframe,
        len(df),
        len(news_articles),
        len(conversation_history) if conversation_history else 0,
        question[:80],
    )

    history = conversation_history or []

    if history:
        # Inject market context into the current question — the history already
        # has the context from the first turn, but we append it here too so the
        # model always has fresh data when the chart may have updated.
        user_prompt = f"{context}\n\n---\nUser Question: {question}"
        return llm.chat_with_history(get_qa_prompt(profile=profile), history, user_prompt)

    user_prompt = f"{context}\n\n---\nUser Question: {question}"
    return llm.chat(get_qa_prompt(profile=profile), user_prompt)


def analyze_chart(symbol: str, timeframe: str, llm: LLMClient) -> str:
    """Fetch data, build context, call the LLM, and return analysis text.

    Raises:
        ValueError: if no market data is available for the symbol/timeframe.
    """
    df = shared_data_provider.get_data_stale_first(symbol, timeframe)

    if df is None or df.empty:
        raise ValueError(
            f"No market data available for {symbol} ({timeframe}). "
            "Verify the symbol is valid and data has been ingested."
        )

    news_articles = shared_news_provider.fetch_news(symbol)
    context = prepare_market_context(df, symbol, timeframe, news_articles=news_articles)
    logger.info(
        "AI analysis requested: %s %s (%d bars, %d news articles, %d chars context)",
        symbol,
        timeframe,
        len(df),
        len(news_articles),
        len(context),
    )

    analysis = llm.chat(get_analysis_prompt(), context)
    return analysis


def _reasoning_full_analysis(
    llm: LLMClient,
    context: str,
    profile: UserProfile | None,
) -> str:
    """Three-pass analysis: draft → critique → refined final output.

    Falls back to the draft if the critique or refinement pass fails,
    so a partial LLM failure never surfaces as a 500 error.
    """
    from src.core.ai.prompts import (
        FULL_ANALYSIS_CRITIQUE_PROMPT,
        FULL_ANALYSIS_REFINE_PROMPT,
        get_full_analysis_prompt,
    )

    draft = llm.chat(get_full_analysis_prompt(profile=profile, model_mode="reasoning"), context)

    try:
        critique = llm.chat(FULL_ANALYSIS_CRITIQUE_PROMPT, draft)
    except Exception as exc:
        logger.warning("Reasoning critique pass failed, returning draft: %s", exc)
        return draft

    try:
        combined = f"DRAFT ANALYSIS:\n{draft}\n\nPEER CRITIQUE:\n{critique}"
        final = llm.chat(FULL_ANALYSIS_REFINE_PROMPT, combined)
        return final
    except Exception as exc:
        logger.warning("Reasoning refinement pass failed, returning draft: %s", exc)
        return draft


def generate_full_analysis(
    symbol: str,
    timeframe: str,
    llm: LLMClient,
    profile: UserProfile | None = None,
    model_mode: AgentModelMode = "standard",
) -> str:
    """Fetch data, build context, and produce a structured analysis report.

    Standard mode: single-turn LLM call with six ## sections. Reasoning mode:
    eight-section structured analysis via draft, critique, and refinement passes.
    When a user profile is provided the system prompt is personalized to match
    the user's experience level and communication tone.

    Raises:
        ValueError: if no market data is available for the symbol/timeframe.
    """
    df = shared_data_provider.get_data_stale_first(symbol, timeframe)

    if df is None or df.empty:
        raise ValueError(
            f"No market data available for {symbol} ({timeframe}). "
            "Verify the symbol is valid and data has been ingested."
        )

    news_articles = shared_news_provider.fetch_news(symbol)
    context = prepare_market_context(df, symbol, timeframe, news_articles=news_articles)

    TIMEFRAME_PAIRS: dict[str, str] = {
        "1D": "4H",
        "1d": "4H",
        "4H": "1H",
        "4h": "1H",
        "1H": "15m",
        "1h": "15m",
    }

    secondary_tf = TIMEFRAME_PAIRS.get(timeframe)
    secondary_context = ""

    if model_mode == "reasoning" and secondary_tf:
        secondary_df = shared_data_provider.get_data_stale_first(symbol, secondary_tf)
        if secondary_df is not None and not secondary_df.empty:
            secondary_context = prepare_market_context(
                secondary_df, symbol, secondary_tf, news_articles=[]
            )
            logger.debug(
                "Secondary timeframe context fetched: %s %s (%d bars)",
                symbol,
                secondary_tf,
                len(secondary_df),
            )
        else:
            logger.debug(
                "Secondary timeframe data unavailable for %s %s — using single timeframe",
                symbol,
                secondary_tf,
            )

    if secondary_context:
        full_context = (
            context
            + f"\n\n--- SECONDARY TIMEFRAME ({secondary_tf}) ---\n"
            + secondary_context
            + "\n\nNote: You have data from two timeframes above. "
            "In the Trend Analysis section, dedicate one paragraph to "
            "identifying any conflicts between the timeframes "
            "(e.g. daily bullish but hourly breaking support) and state which timeframe "
            "takes precedence and why."
        )
    else:
        full_context = context

    logger.info(
        "Full analysis requested: %s %s (%d bars, %d news articles, %d chars context, model_mode=%s)",
        symbol,
        timeframe,
        len(df),
        len(news_articles),
        len(full_context),
        model_mode,
    )

    if model_mode == "reasoning":
        return _reasoning_full_analysis(llm, full_context, profile)
    return llm.chat(get_full_analysis_prompt(profile=profile, model_mode="standard"), full_context)


def run_agent(
    symbol: str,
    timeframe: str,
    goal: str,
    conversation_history: list[dict[str, Any]] | None = None,
    profile: UserProfile | None = None,
    model_mode: AgentModelMode = "standard",
) -> AgentResponse:
    """Run the AI agent that can fetch data, run backtests, and analyze results.

    This is the entry point called by the ``/ai/agent`` router. It delegates
    to the executor which handles the multi-turn tool-calling loop.

    Raises:
        ValueError: if required API keys or model id are not configured for the selected mode.
        openai.AuthenticationError: bad API key.
        openai.RateLimitError: rate limited.
        openai.APIConnectionError: network issue.
        openai.APIError: other API errors.
    """
    logger.info(
        "AI agent requested: %s %s (model_mode=%s, goal=%r, history_len=%d)",
        symbol,
        timeframe,
        model_mode,
        goal[:80],
        len(conversation_history) if conversation_history else 0,
    )

    return execute_agent(
        symbol=symbol,
        timeframe=timeframe,
        goal=goal,
        conversation_history=conversation_history,
        profile=profile,
        model_mode=model_mode,
    )
