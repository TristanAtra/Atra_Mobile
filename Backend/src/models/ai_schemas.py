"""
src/models/ai_schemas.py
Pydantic models for the AI agent system: messages, tool calls, conversation.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from src.models.user_profile import UserProfile

AgentModelMode = Literal["standard", "reasoning"]

# ---------------------------------------------------------------------------
# Tool call models (mirror OpenAI function-calling response shape)
# ---------------------------------------------------------------------------


class ToolCallRequest(BaseModel):
    """A single tool invocation requested by the LLM."""

    id: str
    name: str
    arguments: dict[str, Any]


class ToolCallResult(BaseModel):
    """The result of executing a tool, fed back to the LLM."""

    tool_call_id: str
    name: str
    result: dict[str, Any]
    error: str | None = None


# ---------------------------------------------------------------------------
# Conversation message models
# ---------------------------------------------------------------------------


class AgentMessage(BaseModel):
    """A single message in the agent conversation thread."""

    role: Literal["user", "assistant", "tool"]
    content: str | None = None
    tool_calls: list[ToolCallRequest] | None = None
    tool_call_id: str | None = None


# ---------------------------------------------------------------------------
# Agent API request / response
# ---------------------------------------------------------------------------


class AgentRequest(BaseModel):
    """Request body for POST /ai/agent."""

    symbol: str
    timeframe: str = "1d"
    goal: str = Field(
        ...,
        min_length=3,
        max_length=1000,
        description="What the user wants the AI to do: analyze, suggest strategy, run backtest, etc.",
    )
    conversation_history: list[AgentMessage] = Field(
        default_factory=list,
        description="Previous messages for multi-turn conversation context.",
    )
    user_profile: UserProfile | None = Field(
        default=None,
        description="Optional user trading profile for personalizing AI responses.",
    )
    model_mode: AgentModelMode = Field(
        default="standard",
        description='LLM stack: "standard" (OpenAI) or "reasoning" (xAI Grok API).',
    )


class BacktestResultSummary(BaseModel):
    """Backtest result surfaced in agent responses, including trades for frontend chart sync."""

    total_trades: int
    win_rate: float
    total_return: float
    max_drawdown: float
    sharpe_ratio: float
    profit_factor: float
    strategy_description: str = ""
    trades: list[dict[str, Any]] = Field(default_factory=list)


class AgentToolCallInfo(BaseModel):
    """Metadata about a tool call the agent made, for frontend transparency."""

    tool_name: str
    arguments: dict[str, Any]
    success: bool
    error: str | None = None


class AgentResponse(BaseModel):
    """Response body for POST /ai/agent."""

    symbol: str
    timeframe: str
    response: str
    tool_calls_made: list[AgentToolCallInfo] = Field(default_factory=list)
    backtest_results: list[BacktestResultSummary] = Field(default_factory=list)
    iterations: int = 0
    log_id: str | None = None


# ---------------------------------------------------------------------------
# Conversation persistence models
# ---------------------------------------------------------------------------


class CreateConversationRequest(BaseModel):
    """Create a new conversation thread."""

    title: str = "New conversation"
    symbol: str | None = None
    timeframe: str | None = None
    model_mode: AgentModelMode = "standard"


class UpdateConversationRequest(BaseModel):
    """Partial update for a conversation (e.g. title rename)."""

    title: str | None = None
    symbol: str | None = None
    timeframe: str | None = None


class ConversationSummary(BaseModel):
    """Lightweight conversation for list views."""

    id: str
    title: str
    symbol: str | None = None
    timeframe: str | None = None
    model_mode: AgentModelMode
    created_at: str
    updated_at: str


class SaveMessageRequest(BaseModel):
    """Persist a single message to a conversation."""

    role: Literal["user", "assistant"]
    content: str
    message_type: str = Field(default="chat", pattern=r"^(chat|full_analysis)$")
    sequence: int = Field(..., ge=1)
    tool_calls: list[AgentToolCallInfo] | None = None
    backtest_results: list[BacktestResultSummary] | None = None
    iterations: int | None = None
    log_id: str | None = None


class PersistedMessage(BaseModel):
    """A message loaded from the database."""

    id: str
    role: Literal["user", "assistant"]
    content: str
    message_type: str
    sequence: int
    tool_calls: list[dict[str, Any]] | None = None
    backtest_results: list[dict[str, Any]] | None = None
    iterations: int | None = None
    log_id: str | None = None
    created_at: str


class ConversationDetail(BaseModel):
    """Full conversation with messages."""

    id: str
    title: str
    symbol: str | None = None
    timeframe: str | None = None
    model_mode: AgentModelMode
    created_at: str
    updated_at: str
    messages: list[PersistedMessage]
