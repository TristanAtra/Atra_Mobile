"""
src/core/validation.py
Shared input validation for symbol and timeframe parameters.

Centralises sanitisation so that path traversal is blocked in every
code path (file store, cache, data provider, routers).
"""

import re
from pathlib import Path

VALID_TIMEFRAMES = frozenset({"1m", "5m", "15m", "30m", "1h", "4h", "1d", "1w"})

# Symbols may contain A-Z, 0-9, colon (C:USDJPY, X:BTCUSD), dot (BRK.B),
# and hyphen (BRK-B legacy form that DataProvider normalises).
# Max 30 chars is generous for any real ticker.
_SYMBOL_RE = re.compile(r"^[A-Za-z0-9:.\\-]{1,30}$")


def validate_symbol(symbol: str) -> str:
    """Return the sanitised symbol or raise ``ValueError``.

    Rejects any input that contains path-separator characters (``/``,
    ``\\``), parent-directory sequences (``..``), or other characters
    that are never part of a valid trading symbol.
    """
    symbol = symbol.strip()
    if not symbol:
        raise ValueError("Symbol must not be empty")
    if ".." in symbol:
        raise ValueError(f"Invalid symbol: {symbol!r}")
    if not _SYMBOL_RE.match(symbol):
        raise ValueError(f"Invalid symbol: {symbol!r}")
    return symbol


def validate_timeframe(timeframe: str) -> str:
    """Return the canonical timeframe or raise ``ValueError``.

    Only accepts the canonical forms used by the data layer
    (``1m``, ``5m``, ``15m``, ``30m``, ``1h``, ``4h``, ``1d``, ``1w``).
    """
    timeframe = timeframe.strip().lower()
    if timeframe not in VALID_TIMEFRAMES:
        raise ValueError(
            f"Invalid timeframe {timeframe!r}. "
            f"Must be one of: {', '.join(sorted(VALID_TIMEFRAMES))}"
        )
    return timeframe


def safe_path_within(base: Path, *segments: str) -> Path:
    """Build a path from *base / segments* and verify it stays inside *base*.

    Raises ``ValueError`` if the resolved path escapes the base directory.
    """
    candidate = (base / Path(*segments)).resolve()
    base_resolved = base.resolve()
    if not (candidate == base_resolved or str(candidate).startswith(str(base_resolved) + "/")):
        raise ValueError(f"Path escapes base directory: {candidate}")
    return candidate
