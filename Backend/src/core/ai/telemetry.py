"""
AI request/response telemetry for quality monitoring.

Stores metrics in a bounded in-memory buffer. Thread-safe singleton
following the same pattern as ``DataCacheManager``.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from collections.abc import Sequence

from config import settings

logger = logging.getLogger(__name__)

_MAX_RECORDS = 1000


class AITelemetry:
    """Tracks AI request/response metadata for quality monitoring.

    Stores metrics in memory with a bounded buffer. Provides summary
    statistics for monitoring dashboards.
    """

    _instance: AITelemetry | None = None
    _lock = threading.Lock()

    def __new__(cls) -> AITelemetry:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if self._initialized:
            return
        self._records: deque[dict] = deque(maxlen=_MAX_RECORDS)
        self._data_lock = threading.Lock()
        self._initialized = True
        logger.info("AITelemetry initialised (buffer=%d)", _MAX_RECORDS)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def log_request(
        self,
        endpoint: str,
        symbol: str,
        timeframe: str,
        prompt_variant: str,
        model: str,
        context_length: int,
        response_length: int,
        response_time_ms: int,
        has_all_sections: bool | None = None,
        section_count: int | None = None,
        error: str | None = None,
    ) -> None:
        """Append a request record if response logging is enabled."""
        if not settings.AI_LOG_RESPONSES:
            return

        record: dict = {
            "timestamp": time.time(),
            "endpoint": endpoint,
            "symbol": symbol,
            "timeframe": timeframe,
            "prompt_variant": prompt_variant,
            "model": model,
            "context_length": context_length,
            "response_length": response_length,
            "response_time_ms": response_time_ms,
            "has_all_sections": has_all_sections,
            "section_count": section_count,
            "error": error,
        }

        with self._data_lock:
            self._records.append(record)

        logger.debug(
            "AI telemetry: %s %s/%s variant=%s time=%dms",
            endpoint,
            symbol,
            timeframe,
            prompt_variant,
            response_time_ms,
        )

    def get_summary(self) -> dict:
        """Return aggregate statistics across all stored records."""
        with self._data_lock:
            records = list(self._records)

        total = len(records)
        if total == 0:
            return {
                "total_requests": 0,
                "error_rate": 0.0,
                "avg_response_time_ms": 0.0,
                "avg_response_length": 0.0,
                "prompt_version_counts": {},
                "model_counts": {},
                "section_compliance_rate": 0.0,
                "endpoint_counts": {},
            }

        error_count = sum(1 for r in records if r["error"] is not None)
        avg_time = sum(r["response_time_ms"] for r in records) / total
        avg_length = sum(r["response_length"] for r in records) / total

        prompt_counts: dict[str, int] = {}
        model_counts: dict[str, int] = {}
        endpoint_counts: dict[str, int] = {}

        analyze_total = 0
        analyze_compliant = 0

        for r in records:
            variant = r["prompt_variant"]
            prompt_counts[variant] = prompt_counts.get(variant, 0) + 1

            mdl = r["model"]
            model_counts[mdl] = model_counts.get(mdl, 0) + 1

            ep = r["endpoint"]
            endpoint_counts[ep] = endpoint_counts.get(ep, 0) + 1

            if r["has_all_sections"] is not None:
                analyze_total += 1
                if r["has_all_sections"]:
                    analyze_compliant += 1

        compliance_rate = (
            (analyze_compliant / analyze_total * 100.0) if analyze_total else 0.0
        )

        return {
            "total_requests": total,
            "error_rate": error_count / total * 100.0,
            "avg_response_time_ms": round(avg_time, 2),
            "avg_response_length": round(avg_length, 2),
            "prompt_version_counts": prompt_counts,
            "model_counts": model_counts,
            "section_compliance_rate": round(compliance_rate, 2),
            "endpoint_counts": endpoint_counts,
        }

    def get_recent(self, n: int = 10) -> list[dict]:
        """Return the *n* most recent log entries (newest first)."""
        with self._data_lock:
            items: Sequence[dict] = list(self._records)
        return list(reversed(items[-n:]))

    def clear(self) -> None:
        """Remove all stored records."""
        with self._data_lock:
            self._records.clear()
        logger.info("AITelemetry records cleared")


ai_telemetry = AITelemetry()
