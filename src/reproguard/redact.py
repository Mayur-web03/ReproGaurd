"""Conservative recursive redaction used before any bundle reaches disk."""

from __future__ import annotations

import base64
import binascii
import re
import unicodedata
from collections.abc import Mapping
from typing import Any

REDACTED = "[REDACTED]"
DEFAULT_KEYS = (
    "authorization",
    "cookie",
    "set-cookie",
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "access_key",
    "private_key",
    "session",
    "card",
    "cvv",
    "ssn",
)
_VALUE_PATTERNS = (
    re.compile(r"(?i)\bBearer\s+[^\s,;]+"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(
        r"""(?i)["']?(?:password|passwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|authorization|cookie|ssn|cvv)["']?\s*[:=]\s*(?:"[^\"]*"|'[^']*'|[^,\s}&]+)"""
    ),
)
_CONFUSABLES = str.maketrans(
    {"а": "a", "е": "e", "і": "i", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y"}
)


def redact(value: Any, *, extra_keys: tuple[str, ...] = (), extra_patterns=()) -> tuple[Any, int]:
    """Redact secret-looking keys and values recursively; return result and count."""
    patterns = (*_VALUE_PATTERNS, *extra_patterns)
    key_fragments = tuple(_normalize_key(k) for k in (*DEFAULT_KEYS, *extra_keys))
    count = 0

    def walk(item: Any, key: str = "") -> Any:
        nonlocal count
        if key and any(fragment in _normalize_key(key) for fragment in key_fragments):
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
            for pattern in patterns:
                redacted = pattern.sub(REDACTED, redacted)
            if _looks_like_encoded_secret(redacted, patterns):
                redacted = REDACTED
            if redacted != item:
                count += 1
            return redacted
        return item

    result = walk(value)
    # A second scan ensures no configured key or built-in high-confidence pattern remains.
    if contains_unredacted_sensitive_data(
        result, extra_keys=extra_keys, extra_patterns=extra_patterns
    ):
        raise ValueError("redaction verification failed")
    return result, count


def contains_unredacted_sensitive_data(
    value: Any, *, extra_keys: tuple[str, ...] = (), extra_patterns=()
) -> bool:
    """Return whether a value contains a known secret key or recognizable secret pattern."""
    key_fragments = tuple(_normalize_key(key) for key in (*DEFAULT_KEYS, *extra_keys))
    patterns = (*_VALUE_PATTERNS, *extra_patterns)
    return _contains_sensitive(value, key_fragments, patterns)


def _normalize_key(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold().translate(_CONFUSABLES)
    return re.sub(r"[^a-z0-9]", "", normalized)


def _looks_like_encoded_secret(value: str, patterns) -> bool:
    candidate = value.strip()
    if len(candidate) < 16 or not re.fullmatch(r"[A-Za-z0-9_+/=-]+", candidate):
        return False
    try:
        decoded = base64.b64decode(candidate + "=" * (-len(candidate) % 4), validate=True).decode(
            "utf-8"
        )
    except (binascii.Error, UnicodeDecodeError, ValueError):
        return False
    return any(pattern.search(decoded) for pattern in patterns) or bool(
        re.search(r"(?i)(password|passwd|secret|token|api[_-]?key|authorization)\s*[:=]", decoded)
    )


def _contains_sensitive(value: Any, key_fragments: tuple[str, ...], patterns) -> bool:
    if isinstance(value, Mapping):
        for key, child in value.items():
            if any(fragment in _normalize_key(str(key)) for fragment in key_fragments):
                if child != REDACTED:
                    return True
            if _contains_sensitive(child, key_fragments, patterns):
                return True
    elif isinstance(value, (list, tuple)):
        return any(_contains_sensitive(child, key_fragments, patterns) for child in value)
    elif isinstance(value, str):
        return any(pattern.search(value) for pattern in patterns) or _looks_like_encoded_secret(
            value, patterns
        )
    return False
