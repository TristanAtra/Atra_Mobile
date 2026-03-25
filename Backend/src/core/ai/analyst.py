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
from src.core.dependencies import shared_data_provider, shared_news_provider
from src.models.ai_schemas import AgentResponse

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are a professional technical analyst with 20 years of experience. \
You will receive structured market data including price action, indicators, \
volatility metrics, and key levels.

Produce a detailed technical analysis report in Markdown with the following sections:

## Trend Analysis
Evaluate the trend using SMA(20), SMA(50), and EMA(21). Discuss the \
relationship between these averages (golden/death cross proximity, price \
relative to each). State whether the trend is bullish, bearish, or neutral. \
Note any divergence between short-term and long-term trends.

## Momentum Assessment
Analyze RSI(14): current value, zone (overbought >70, oversold <30, neutral), \
and direction over the last 5 bars. Analyze MACD: line vs signal, histogram \
direction (expanding/contracting), and any recent crossovers. Discuss whether \
momentum confirms or diverges from the trend.

## Volatility Profile
Assess Bollinger Band(20,2): current price position within the bands (as %), \
band width trend (expanding/contracting). Assess ATR(14): absolute value, \
as % of price, and trend. Discuss what the volatility profile implies for \
potential moves.

## Support & Resistance
List the most important S/R levels from the data. For each level, state: \
the price, distance from current price (%), and whether it was derived from \
20-bar or 50-bar lookback. Identify which level is most likely to be tested next.

## Price Structure
Describe whether the market is making higher highs/higher lows (uptrend), \
lower highs/lower lows (downtrend), or mixed/consolidating. Reference the \
specific values.

## Trading Bias
State your directional bias (bullish, bearish, or neutral) with the top \
2-3 supporting factors. If the setup is unclear, say so.

Rules:
- Reference actual numbers from the data — do not make up values.
- Be objective and factual. This is analysis, not financial advice.
- Keep each section to 3-5 sentences.
- Do not add disclaimers or legal warnings — the application handles that.
- When recent news articles are provided, incorporate their sentiment and \
key developments into your analysis. Note any alignment or conflict between \
news sentiment and technical signals.\
"""


CLASSIFICATION_PROMPT = (
    "You are a content classifier. Respond with only YES or NO. "
    "Is the following question related to financial markets, trading, "
    "technical analysis, or investing?"
)


def classify_question(question: str, llm: LLMClient) -> bool:
    """Return True if the question is related to finance/trading.

    Uses a cheap LLM call with a strict YES/NO system prompt.
    """
    response = llm.chat(CLASSIFICATION_PROMPT, question)
    return response.strip().upper().startswith("YES")


SYSTEM_PROMPT_QA = """\
You are a professional technical analyst assistant. You help traders \
understand market conditions by analyzing technical data.

Answer the user's question using the market data provided below. \
Reference specific indicator values and price levels from the data \
to support your answer.

Use Markdown. Be concise but thorough. Use 2-5 paragraphs.

Rules:
- Only reference data that is provided — do not make up values.
- Explain your reasoning step by step.
- This is educational analysis, not financial advice.
- Never tell the user to buy, sell, or hold.
- Never use words like 'recommend', 'should', or 'guaranteed'.
- If the question cannot be answered from the provided data, say so honestly.\
"""


class QuestionRejectedError(ValueError):
    """Raised when a user question fails finance/trading relevance classification."""


def ask_chart_question(symbol: str, timeframe: str, question: str, llm: LLMClient) -> str:
    """Classify, build context, and answer a user question about the chart.

    Raises:
        QuestionRejectedError: if the question is not finance/trading related.
        ValueError: if no market data is available for the symbol/timeframe.
    """
    if not classify_question(question, llm):
        raise QuestionRejectedError("Please ask a question related to financial markets or trading.")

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

    return llm.chat(SYSTEM_PROMPT_QA, user_prompt)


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

    analysis = llm.chat(SYSTEM_PROMPT, context)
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
