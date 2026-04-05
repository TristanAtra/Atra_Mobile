"""
AI agent executor — orchestration loop for LLM tool-calling.

Flow:
1. Build system prompt + user goal + conversation history
2. Send to LLM with available tools
3. If LLM returns tool_calls → execute them → feed results back → repeat
4. If LLM returns text content → that's the final response
5. Cap iterations to prevent runaway loops

This module uses the OpenAI SDK directly (via the raw client) because
the existing LLMClient protocol only supports simple chat — it has no
tool-calling interface.  The executor is the only module besides
llm_client.py that touches the OpenAI SDK, keeping the boundary clean.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any

import openai

from config import settings
from src.core.ai.prompts import get_agent_prompt
from src.core.ai.tools import TOOL_FUNCTIONS, TOOL_SCHEMAS
from src.models.ai_schemas import (
    AgentModelMode,
    AgentResponse,
    AgentToolCallInfo,
    BacktestResultSummary,
)
from src.models.user_profile import UserProfile

logger = logging.getLogger(__name__)

MAX_ITERATIONS = 6
TOOL_TIMEOUT_SECONDS = 60
# Backwards-compatible name for tests and imports; prefer settings.AI_AGENT_TIMEOUT_SECONDS.
AGENT_TOTAL_TIMEOUT_SECONDS = 180
_BACKTEST_RESULT_KEYS = frozenset(
    {"total_trades", "win_rate", "total_return", "max_drawdown", "sharpe_ratio", "profit_factor"}
)

AGENT_SYSTEM_PROMPT = get_agent_prompt()


def _resolve_agent_llm(model_mode: AgentModelMode) -> tuple[Any, str, float]:
    """Return (OpenAI-compatible client, model id, temperature) for the agent loop."""
    if model_mode == "standard":
        api_key = settings.OPENAI_API_KEY
        if not api_key:
            raise ValueError("OPENAI_API_KEY is not set.")
        if not settings.AI_STANDARD_MODEL:
            raise ValueError(
                "AI_STANDARD_MODEL is not set. Set it to your OpenAI model id for standard agent mode. "
                "Legacy env name AI_MODEL is still accepted."
            )
        client = openai.OpenAI(api_key=api_key)
        return client, settings.AI_STANDARD_MODEL, settings.AI_TEMPERATURE

    api_key = settings.XAI_API_KEY
    if not api_key:
        raise ValueError("Reasoning mode requires XAI_API_KEY or GROK_API_KEY to be set in the server environment.")
    if not settings.AI_REASONING_MODEL:
        raise ValueError(
            "AI_REASONING_MODEL is not set. Set it to your xAI reasoning model id. "
            "Legacy env name GROK_REASONING_MODEL is still accepted."
        )
    client = openai.OpenAI(api_key=api_key, base_url=settings.XAI_API_BASE)
    return client, settings.AI_REASONING_MODEL, settings.AI_REASONING_TEMPERATURE


def execute_agent(
    symbol: str,
    timeframe: str,
    goal: str,
    conversation_history: list[dict[str, Any]] | None = None,
    profile: UserProfile | None = None,
    model_mode: AgentModelMode = "standard",
) -> AgentResponse:
    """Run the agent loop: prompt → LLM → tool calls → repeat → final answer.

    Args:
        symbol: Trading symbol (e.g. "AAPL").
        timeframe: Chart timeframe (e.g. "1d").
        goal: Free-form user goal / question.
        conversation_history: Optional prior messages for multi-turn context.
        model_mode: ``standard`` (OpenAI) or ``reasoning`` (xAI Grok-compatible API).

    Returns:
        AgentResponse with the final text, tool call metadata, and any backtest summaries.

    Raises:
        openai.AuthenticationError: Bad API key.
        openai.RateLimitError: Rate limited.
        openai.APIConnectionError: Network issue.
        openai.APIError: Other API errors.
        ValueError: Required API keys or model id missing for the selected mode.
    """
    client, model, temperature = _resolve_agent_llm(model_mode)
    agent_timeout = (
        settings.AI_AGENT_REASONING_TIMEOUT_SECONDS if model_mode == "reasoning" else settings.AI_AGENT_TIMEOUT_SECONDS
    )

    system_prompt = get_agent_prompt(profile=profile, model_mode=model_mode)
    messages = _build_initial_messages(symbol, timeframe, goal, conversation_history, system_prompt)
    tool_calls_made: list[AgentToolCallInfo] = []
    backtest_results: list[BacktestResultSummary] = []
    iterations = 0
    start_time = time.monotonic()
    final_content = ""

    for iteration in range(MAX_ITERATIONS):
        iterations = iteration + 1

        elapsed = time.monotonic() - start_time
        if elapsed > agent_timeout:
            logger.warning(
                "Agent total timeout reached (%.1fs, cap=%ds, model_mode=%s) at iteration %d",
                elapsed,
                agent_timeout,
                model_mode,
                iterations,
            )
            final_content = _force_final_response(client, model, messages, temperature)
            break

        logger.info(
            "Agent iteration %d for %s %s (model_mode=%s, goal=%r, elapsed=%.1fs)",
            iterations,
            symbol,
            timeframe,
            model_mode,
            goal[:60],
            elapsed,
        )

        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                tools=TOOL_SCHEMAS,
                tool_choice="auto",
                temperature=temperature,
            )
        except (openai.APIConnectionError, openai.APIError) as exc:
            logger.error("LLM call failed at iteration %d: %s", iterations, exc)
            raise

        choice = response.choices[0]
        assistant_message = choice.message

        if not assistant_message.tool_calls:
            final_content = assistant_message.content or ""
            messages.append({"role": "assistant", "content": final_content})
            break

        messages.append(_serialize_assistant_message(assistant_message))

        for tool_call in assistant_message.tool_calls:
            tc_name = tool_call.function.name
            tc_id = tool_call.id

            try:
                tc_args = json.loads(tool_call.function.arguments)
            except json.JSONDecodeError:
                logger.warning("Failed to parse tool call arguments for %s", tc_name)
                tc_args = {}

            tool_start = time.monotonic()
            result, error = _execute_tool(tc_name, tc_args)
            tool_elapsed = time.monotonic() - tool_start

            if tool_elapsed > TOOL_TIMEOUT_SECONDS:
                logger.warning(
                    "Tool %s took %.1fs (exceeds %ds soft limit)",
                    tc_name,
                    tool_elapsed,
                    TOOL_TIMEOUT_SECONDS,
                )

            tool_calls_made.append(
                AgentToolCallInfo(
                    tool_name=tc_name,
                    arguments=tc_args,
                    success=error is None,
                    error=error,
                )
            )

            trades_for_frontend = result.pop("_trades", [])

            if _is_backtest_result(result):
                desc = _describe_backtest(tc_name, tc_args)
                backtest_results.append(
                    BacktestResultSummary(
                        total_trades=result.get("total_trades", 0),
                        win_rate=result.get("win_rate", 0.0),
                        total_return=result.get("total_return", 0.0),
                        max_drawdown=result.get("max_drawdown", 0.0),
                        sharpe_ratio=result.get("sharpe_ratio", 0.0),
                        profit_factor=result.get("profit_factor", 0.0),
                        strategy_description=desc,
                        trades=trades_for_frontend,
                    )
                )

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc_id,
                    "content": json.dumps(result, default=str),
                }
            )
    else:
        final_content = _force_final_response(client, model, messages, temperature)

    total_elapsed = time.monotonic() - start_time
    logger.info(
        "Agent completed: %s %s (model_mode=%s), %d iterations, %d tool calls, %.1fs total",
        symbol,
        timeframe,
        model_mode,
        iterations,
        len(tool_calls_made),
        total_elapsed,
    )

    return AgentResponse(
        symbol=symbol,
        timeframe=timeframe,
        response=final_content,
        tool_calls_made=tool_calls_made,
        backtest_results=backtest_results,
        iterations=iterations,
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _force_final_response(
    client: Any,
    model: str,
    messages: list[dict[str, Any]],
    temperature: float,
) -> str:
    """Force the LLM to produce a final text response (no more tool calls)."""
    messages.append(
        {
            "role": "user",
            "content": (
                "You have reached the maximum number of tool calls. "
                "Please provide your final response now based on the data you have collected. "
                "Match the depth and format to what the user originally asked — use the "
                "structured six-section format only if a full technical analysis was requested, "
                "otherwise respond concisely in prose."
            ),
        }
    )
    try:
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
        )
        return response.choices[0].message.content or ""
    except (openai.APIConnectionError, openai.APIError) as exc:
        logger.error("Failed to get final response from LLM: %s", exc)
        raise


def _build_initial_messages(
    symbol: str,
    timeframe: str,
    goal: str,
    conversation_history: list[dict[str, Any]] | None,
    system_prompt: str | None = None,
) -> list[dict[str, Any]]:
    """Assemble the initial message list for the LLM."""
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt or AGENT_SYSTEM_PROMPT},
    ]

    if conversation_history:
        for msg in conversation_history:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})

    user_prompt = (
        f"Default symbol: {symbol}\nDefault timeframe: {timeframe}\n\n"
        f"User request: {goal}\n\n"
        f"Note: If the user explicitly asks about a different symbol or asset in their "
        f"request, use that symbol instead of the default when calling tools. "
        f"Common mappings: 'crude oil' = 'USO', 'gold' = 'GLD', 'silver' = 'SLV', "
        f"'natural gas' = 'UNG', 'S&P 500' or 'SPX' = 'SPY', 'Nasdaq' = 'QQQ', "
        f"'Dow Jones' or 'DJIA' = 'DIA', 'Bitcoin' or 'BTC' = 'X:BTCUSD', "
        f"'Ethereum' or 'ETH' = 'X:ETHUSD'."
    )
    messages.append({"role": "user", "content": user_prompt})

    return messages


def _serialize_assistant_message(message: Any) -> dict[str, Any]:
    """Convert an OpenAI ChatCompletionMessage with tool_calls to a dict."""
    msg: dict[str, Any] = {"role": "assistant", "content": message.content or ""}
    if message.tool_calls:
        msg["tool_calls"] = [
            {
                "id": tc.id,
                "type": "function",
                "function": {
                    "name": tc.function.name,
                    "arguments": tc.function.arguments,
                },
            }
            for tc in message.tool_calls
        ]
    return msg


def _execute_tool(name: str, arguments: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
    """Dispatch a tool call and return (result_dict, error_or_none)."""
    func = TOOL_FUNCTIONS.get(name)
    if func is None:
        error_msg = f"Unknown tool: {name}"
        logger.warning(error_msg)
        return {"error": error_msg}, error_msg

    try:
        result = func(**arguments)
        if isinstance(result, dict) and "error" in result:
            return result, result["error"]
        return result, None
    except TypeError as exc:
        error_msg = f"Invalid arguments for {name}: {exc}"
        logger.warning(error_msg)
        return {"error": error_msg}, error_msg
    except Exception as exc:
        error_msg = f"Tool {name} failed: {exc}"
        logger.warning(error_msg)
        return {"error": error_msg}, error_msg


def _is_backtest_result(result: dict[str, Any]) -> bool:
    """Check if a tool result contains backtest metrics."""
    return isinstance(result, dict) and "error" not in result and _BACKTEST_RESULT_KEYS.issubset(result.keys())


def _describe_backtest(tool_name: str, args: dict[str, Any]) -> str:
    """Build a human-readable description of which backtest was run."""
    symbol = args.get("symbol", "?")
    timeframe = args.get("timeframe", "?")

    if tool_name == "run_backtest":
        strategy = args.get("strategy", "?")
        params = args.get("params", {})
        parts = [f"{strategy} on {symbol} {timeframe}"]
        if "fast_period" in params and "slow_period" in params:
            parts.append(f"MA({params['fast_period']}/{params['slow_period']})")
        if "tp" in params:
            parts.append(f"TP={params['tp']}%")
        if "sl" in params:
            parts.append(f"SL={params['sl']}%")
        return " | ".join(parts)

    if tool_name == "run_multi_indicator_backtest":
        indicators = args.get("indicators", [])
        ind_types = [i.get("type", "?") for i in indicators]
        return f"multi-indicator ({', '.join(ind_types)}) on {symbol} {timeframe}"

    if tool_name == "run_quick_start_backtest":
        ind_type = args.get("indicator_type", "?")
        return f"quick-start {ind_type} regime on {symbol} {timeframe}"

    if tool_name == "find_best_strategy":
        opt = args.get("optimize_for", "sharpe_ratio")
        types = args.get("indicator_types")
        scope = f"({', '.join(types)})" if types else "(all types)"
        return f"strategy search {scope} optimize={opt} on {symbol} {timeframe}"

    return f"{tool_name} on {symbol} {timeframe}"
