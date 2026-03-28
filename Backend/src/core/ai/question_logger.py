"""
src/core/ai/question_logger.py
Fire-and-forget logging of AI question interactions to Supabase.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


def log_ai_question(
    supabase_client: Any,
    user_id: str,
    question: str,
    symbol: str,
    timeframe: str,
    endpoint: str,
    market_context: dict[str, Any] | str | None = None,
) -> str | None:
    """Insert one row into ai_question_log and return its id.

    Never raises — logs a warning on any failure so the caller's
    critical path is never blocked.

    Args:
        supabase_client: An initialised Supabase client (or None).
        user_id: UUID string from the JWT sub claim.
        question: The user's question or agent goal text.
        symbol: Ticker symbol the question was asked about.
        timeframe: Chart timeframe (e.g. "1d").
        endpoint: Which endpoint handled this request (e.g. "/ai/ask").
        market_context: Optional context snapshot — dict or formatted string.

    Returns:
        The UUID string of the inserted row, or None on any failure.
    """
    if supabase_client is None:
        return None

    context_payload: dict[str, Any] | None
    if isinstance(market_context, str):
        context_payload = {"formatted": market_context} if market_context else None
    else:
        context_payload = market_context

    row: dict[str, Any] = {
        "user_id": user_id,
        "question": question,
        "symbol": symbol,
        "timeframe": timeframe,
        "endpoint": endpoint,
    }
    if context_payload is not None:
        row["market_context"] = context_payload

    try:
        result = supabase_client.table("ai_question_log").insert(row).execute()
        inserted = result.data
        if inserted and isinstance(inserted, list) and len(inserted) > 0:
            return inserted[0].get("id")
        logger.warning(
            "ai_question_log insert returned no data (check RLS policies) for endpoint=%s",
            endpoint,
        )
        return None
    except Exception as exc:
        logger.warning(
            "Failed to log AI question (endpoint=%s, symbol=%s): %s",
            endpoint,
            symbol,
            exc,
        )
        return None
