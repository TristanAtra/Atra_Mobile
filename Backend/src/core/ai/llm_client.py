"""
LLM client abstraction layer.

Defines the LLMClient Protocol and provider implementations.
All LLM interactions in the codebase go through this module —
business logic never imports provider SDKs directly.
"""

from __future__ import annotations

import logging
from typing import Protocol, runtime_checkable

import openai

from config import settings

logger = logging.getLogger(__name__)


@runtime_checkable
class LLMClient(Protocol):
    """Protocol that all LLM provider clients must implement."""

    def chat(self, system_prompt: str, user_prompt: str) -> str: ...

    def chat_with_history(
        self,
        system_prompt: str,
        history: list[dict[str, str]],
        user_prompt: str,
    ) -> str: ...


class OpenAIClient:
    """LLMClient implementation backed by the OpenAI API."""

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str | None = None,
    ) -> None:
        if base_url is not None:
            self._client = openai.OpenAI(api_key=api_key, base_url=base_url)
        else:
            self._client = openai.OpenAI(api_key=api_key)
        self._model = model

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        return self.chat_with_history(system_prompt, [], user_prompt)

    def chat_with_history(
        self,
        system_prompt: str,
        history: list[dict[str, str]],
        user_prompt: str,
    ) -> str:
        """Send a multi-turn conversation to the LLM.

        Args:
            system_prompt: The system message placed first.
            history: Prior turns as a list of {"role": "user"|"assistant", "content": str}.
                     Capped internally at the last 10 turns to bound token usage.
            user_prompt: The new user message appended after history.
        """
        MAX_HISTORY_TURNS = 10
        trimmed = history[-MAX_HISTORY_TURNS:] if len(history) > MAX_HISTORY_TURNS else history

        messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
        messages.extend(trimmed)
        messages.append({"role": "user", "content": user_prompt})

        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=messages,  # type: ignore[arg-type]
                temperature=settings.AI_TEMPERATURE,
            )
        except openai.AuthenticationError as exc:
            logger.error("OpenAI authentication failed: %s", exc)
            raise
        except openai.RateLimitError as exc:
            logger.warning("OpenAI rate limit hit: %s", exc)
            raise
        except openai.APIConnectionError as exc:
            logger.error("OpenAI connection error: %s", exc)
            raise
        except openai.APIError as exc:
            logger.error("OpenAI API error: %s", exc)
            raise

        return response.choices[0].message.content or ""


def create_llm_client() -> LLMClient:
    """Factory that returns the configured LLM client.

    Reads provider settings from ``config.settings``. Currently only
    OpenAI is supported; extend the factory when adding new providers.
    """
    api_key = settings.OPENAI_API_KEY
    if not api_key:
        raise ValueError("OPENAI_API_KEY is not set. Configure it in .env.local or environment variables.")
    if not settings.AI_STANDARD_MODEL:
        raise ValueError(
            "AI_STANDARD_MODEL is not set. Set it to your OpenAI model id for standard mode "
            "(analyze, ask, agent). Legacy env name AI_MODEL is still accepted."
        )

    return OpenAIClient(api_key=api_key, model=settings.AI_STANDARD_MODEL)


def create_reasoning_llm_client() -> LLMClient:
    """Return an LLMClient backed by the xAI reasoning model (Grok-compatible API)."""
    api_key = settings.XAI_API_KEY
    if not api_key:
        raise ValueError("Reasoning mode requires XAI_API_KEY or GROK_API_KEY to be set.")
    if not settings.AI_REASONING_MODEL:
        raise ValueError("AI_REASONING_MODEL is not set. Set it to your xAI reasoning model id.")

    return OpenAIClient(
        api_key=api_key,
        model=settings.AI_REASONING_MODEL,
        base_url=settings.XAI_API_BASE,
    )
