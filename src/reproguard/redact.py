"""Conservative recursive redaction used before any bundle reaches disk."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

REDACTED = "[REDACTED]"
DEFAULT_KEYS = (
    "authorization", "cookie", "set-cookie", "password", "passwd", "secret", "token",
    "api_key", "apikey", "access_key", "private_key", "session", "card", "cvv", "ssn",
)
_VALUE_PATTERNS = (
    re.compile(r"(?i)\bBearer\s+[^\s,;]+"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
)


def redact(value: Any, *, extra_keys: tuple[str, ...] = (), extra_patterns=()) -> tuple[Any, int]:
    """Redact secret-looking keys and values recursively; return result and count."""
    key_fragments = tuple(k.casefold() for k in (*DEFAULT_KEYS, *extra_keys))
    count = 0

    def walk(item: Any, key: str = "") -> Any:
        nonlocal count
        if key and any(fragment in key.casefold() for fragment in key_fragments):
            count += 1
            return REDACTED
        if isinstance(item, Mapping):
            return {str(k): walk(v, str(k)) for k, v in item.items()}
        if isinstance(item, list):
            return [walk(v) for v in item]
        if isinstance(item, tuple):
            return [walk(v) for v in item]
        if isinstance(item, str):
            redacted = item
            for pattern in (*_VALUE_PATTERNS, *extra_patterns):
                redacted = pattern.sub(REDACTED, redacted)
            if redacted != item:
                count += 1
            return redacted
        return item

    result = walk(value)
    # A second scan ensures no configured key or built-in high-confidence pattern remains.
    if _contains_sensitive(result, key_fragments):
        raise ValueError("redaction verification failed")
    return result, count


def _contains_sensitive(value: Any, key_fragments: tuple[str, ...]) -> bool:
    if isinstance(value, Mapping):
        for key, child in value.items():
            if any(fragment in str(key).casefold() for fragment in key_fragments):
                if child != REDACTED:
                    return True
            if _contains_sensitive(child, key_fragments):
                return True
    elif isinstance(value, (list, tuple)):
        return any(_contains_sensitive(child, key_fragments) for child in value)
    elif isinstance(value, str):
        return any(pattern.search(value) for pattern in _VALUE_PATTERNS)
    return False
