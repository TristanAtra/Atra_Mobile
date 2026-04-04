"""
src/routers/ai_conversations.py
CRUD endpoints for AI conversation persistence (chat threads + messages).
"""

import logging

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from config import settings
from src.models.ai_schemas import (
    ConversationDetail,
    ConversationSummary,
    CreateConversationRequest,
    PersistedMessage,
    SaveMessageRequest,
    UpdateConversationRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter()


# ---------------------------------------------------------------------------
# Supabase client (shared with ai.py pattern)
# ---------------------------------------------------------------------------


def _init_supabase_client():
    """Initialize Supabase client for conversation persistence."""
    url = getattr(settings, "SUPABASE_URL", "") or ""
    key = getattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "") or ""
    if not url or not key:
        logger.warning("Conversation persistence disabled: SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY not set")
        return None
    try:
        from supabase import create_client

        client = create_client(url, key)
        logger.info("Conversation persistence Supabase client initialized (URL=%s...)", url[:30])
        return client
    except Exception as exc:
        logger.warning("Supabase client not available for conversation persistence: %s", exc)
        return None


_supabase_client = _init_supabase_client()


def _require_user_and_supabase(http_request: Request) -> tuple[str, object]:
    """Extract authenticated user_id and verify Supabase client is available."""
    user_id: str | None = getattr(http_request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    if _supabase_client is None:
        raise HTTPException(status_code=503, detail="Persistence service is not configured")
    return user_id, _supabase_client


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post("/ai/conversations", response_model=ConversationSummary, status_code=201)
def create_conversation(body: CreateConversationRequest, http_request: Request) -> ConversationSummary:
    """Create a new conversation thread."""
    user_id, sb = _require_user_and_supabase(http_request)

    try:
        result = (
            sb.table("ai_conversations")
            .insert(
                {
                    "user_id": user_id,
                    "title": body.title,
                    "symbol": body.symbol,
                    "timeframe": body.timeframe,
                    "model_mode": body.model_mode,
                }
            )
            .execute()
        )
        row = result.data[0]
    except Exception as exc:
        logger.error("Failed to create conversation for user=%s: %s", user_id, exc)
        raise HTTPException(status_code=500, detail="Failed to create conversation") from exc

    return ConversationSummary(
        id=row["id"],
        title=row["title"],
        symbol=row.get("symbol"),
        timeframe=row.get("timeframe"),
        model_mode=row["model_mode"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@router.get("/ai/conversations", response_model=list[ConversationSummary])
def list_conversations(http_request: Request) -> list[ConversationSummary]:
    """List the user's most recent conversations (max 20)."""
    user_id, sb = _require_user_and_supabase(http_request)

    try:
        result = (
            sb.table("ai_conversations")
            .select("*")
            .eq("user_id", user_id)
            .order("updated_at", desc=True)
            .limit(20)
            .execute()
        )
    except Exception as exc:
        logger.error("Failed to list conversations for user=%s: %s", user_id, exc)
        raise HTTPException(status_code=500, detail="Failed to list conversations") from exc

    return [
        ConversationSummary(
            id=row["id"],
            title=row["title"],
            symbol=row.get("symbol"),
            timeframe=row.get("timeframe"),
            model_mode=row["model_mode"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
        for row in result.data
    ]


@router.get("/ai/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation_id: str, http_request: Request) -> ConversationDetail:
    """Load a conversation with all its messages."""
    user_id, sb = _require_user_and_supabase(http_request)

    try:
        conv_result = (
            sb.table("ai_conversations").select("*").eq("id", conversation_id).eq("user_id", user_id).execute()
        )
    except Exception as exc:
        logger.error("Failed to fetch conversation=%s for user=%s: %s", conversation_id, user_id, exc)
        raise HTTPException(status_code=500, detail="Failed to load conversation") from exc

    if not conv_result.data:
        raise HTTPException(status_code=404, detail="Conversation not found")

    conv = conv_result.data[0]

    try:
        msg_result = (
            sb.table("ai_messages").select("*").eq("conversation_id", conversation_id).order("sequence").execute()
        )
    except Exception as exc:
        logger.error("Failed to fetch messages for conversation=%s: %s", conversation_id, exc)
        raise HTTPException(status_code=500, detail="Failed to load messages") from exc

    messages = [
        PersistedMessage(
            id=row["id"],
            role=row["role"],
            content=row["content"],
            message_type=row["message_type"],
            sequence=row["sequence"],
            tool_calls=row.get("tool_calls"),
            backtest_results=row.get("backtest_results"),
            iterations=row.get("iterations"),
            log_id=row.get("log_id"),
            created_at=row["created_at"],
        )
        for row in msg_result.data
    ]

    return ConversationDetail(
        id=conv["id"],
        title=conv["title"],
        symbol=conv.get("symbol"),
        timeframe=conv.get("timeframe"),
        model_mode=conv["model_mode"],
        created_at=conv["created_at"],
        updated_at=conv["updated_at"],
        messages=messages,
    )


@router.post(
    "/ai/conversations/{conversation_id}/messages",
    response_model=PersistedMessage,
    status_code=201,
)
def save_message(conversation_id: str, body: SaveMessageRequest, http_request: Request) -> PersistedMessage:
    """Append a message to a conversation."""
    user_id, sb = _require_user_and_supabase(http_request)

    # Verify the conversation belongs to this user
    try:
        conv_check = (
            sb.table("ai_conversations").select("id").eq("id", conversation_id).eq("user_id", user_id).execute()
        )
    except Exception as exc:
        logger.error("Failed to verify conversation=%s for user=%s: %s", conversation_id, user_id, exc)
        raise HTTPException(status_code=500, detail="Failed to save message") from exc

    if not conv_check.data:
        raise HTTPException(status_code=404, detail="Conversation not found")

    row_data: dict = {
        "conversation_id": conversation_id,
        "sequence": body.sequence,
        "role": body.role,
        "content": body.content,
        "message_type": body.message_type,
    }
    if body.tool_calls is not None:
        row_data["tool_calls"] = [tc.model_dump() for tc in body.tool_calls]
    if body.backtest_results is not None:
        row_data["backtest_results"] = [br.model_dump() for br in body.backtest_results]
    if body.iterations is not None:
        row_data["iterations"] = body.iterations
    if body.log_id is not None:
        row_data["log_id"] = body.log_id

    try:
        result = sb.table("ai_messages").insert(row_data).execute()
        msg_row = result.data[0]
    except Exception as exc:
        logger.error(
            "Failed to save message seq=%d to conversation=%s: %s",
            body.sequence,
            conversation_id,
            exc,
        )
        raise HTTPException(status_code=500, detail="Failed to save message") from exc

    # Touch conversation updated_at
    try:
        sb.table("ai_conversations").update({"updated_at": "now()"}).eq("id", conversation_id).execute()
    except Exception as exc:
        logger.warning("Failed to touch updated_at for conversation=%s: %s", conversation_id, exc)

    return PersistedMessage(
        id=msg_row["id"],
        role=msg_row["role"],
        content=msg_row["content"],
        message_type=msg_row["message_type"],
        sequence=msg_row["sequence"],
        tool_calls=msg_row.get("tool_calls"),
        backtest_results=msg_row.get("backtest_results"),
        iterations=msg_row.get("iterations"),
        log_id=msg_row.get("log_id"),
        created_at=msg_row["created_at"],
    )


@router.patch("/ai/conversations/{conversation_id}", response_model=ConversationSummary)
def update_conversation(
    conversation_id: str, body: UpdateConversationRequest, http_request: Request
) -> ConversationSummary:
    """Partially update a conversation (e.g. rename title)."""
    user_id, sb = _require_user_and_supabase(http_request)

    updates: dict = {}
    if body.title is not None:
        updates["title"] = body.title
    if body.symbol is not None:
        updates["symbol"] = body.symbol
    if body.timeframe is not None:
        updates["timeframe"] = body.timeframe

    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")

    try:
        result = sb.table("ai_conversations").update(updates).eq("id", conversation_id).eq("user_id", user_id).execute()
        if not result.data:
            raise HTTPException(status_code=404, detail="Conversation not found")
        row = result.data[0]
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Failed to update conversation=%s for user=%s: %s", conversation_id, user_id, exc)
        raise HTTPException(status_code=500, detail="Failed to update conversation") from exc

    return ConversationSummary(
        id=row["id"],
        title=row["title"],
        symbol=row.get("symbol"),
        timeframe=row.get("timeframe"),
        model_mode=row["model_mode"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@router.delete("/ai/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: str, http_request: Request) -> Response:
    """Delete a conversation and all its messages (CASCADE)."""
    user_id, sb = _require_user_and_supabase(http_request)

    try:
        result = sb.table("ai_conversations").delete().eq("id", conversation_id).eq("user_id", user_id).execute()
        if not result.data:
            raise HTTPException(status_code=404, detail="Conversation not found")
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Failed to delete conversation=%s for user=%s: %s", conversation_id, user_id, exc)
        raise HTTPException(status_code=500, detail="Failed to delete conversation") from exc

    return Response(status_code=204)
