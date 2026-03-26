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
from src.core.ai.prompts import CLASSIFICATION_PROMPT, get_analysis_prompt, get_qa_prompt
from src.core.dependencies import shared_data_provider, shared_news_provider
from src.models.ai_schemas import AgentResponse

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


def ask_chart_question(symbol: str, timeframe: str, question: str, llm: LLMClient) -> str:
    """Classify, build context, and answer a user question about the chart.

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
    user_prompt = f"{context}\n\n---\nUser Question: {question}"

    logger.info(
        "AI Q&A requested: %s %s (%d bars, %d news articles, question=%r)",
        symbol,
        timeframe,
        len(df),
        len(news_articles),
        question[:80],
    )

    return llm.chat(get_qa_prompt(), user_prompt)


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


def run_agent(
    symbol: str,
    timeframe: str,
    goal: str,
    conversation_history: list[dict[str, Any]] | None = None,
) -> AgentResponse:
    """Run the AI agent that can fetch data, run backtests, and analyze results.

    This is the entry point called by the ``/ai/agent`` router. It delegates
    to the executor which handles the multi-turn tool-calling loop.

    Raises:
        ValueError: if OPENAI_API_KEY is not configured.
        openai.AuthenticationError: bad API key.
        openai.RateLimitError: rate limited.
        openai.APIConnectionError: network issue.
        openai.APIError: other API errors.
    """
    logger.info(
        "AI agent requested: %s %s (goal=%r, history_len=%d)",
        symbol,
        timeframe,
        goal[:80],
        len(conversation_history) if conversation_history else 0,
    )

    return execute_agent(
        symbol=symbol,
        timeframe=timeframe,
        goal=goal,
        conversation_history=conversation_history,
    )
