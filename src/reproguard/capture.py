"""Request snapshot helpers for ASGI HTTP scopes."""

from __future__ import annotations

import base64
import json
from collections import defaultdict
from urllib.parse import parse_qsl
from typing import Any


def request_snapshot(scope: dict[str, Any], body: bytes, *, truncated: bool) -> dict[str, Any]:
    headers: dict[str, Any] = {}
    for raw_name, raw_value in scope.get("headers", []):
        name = raw_name.decode("latin-1").lower()
        value = raw_value.decode("latin-1")
        if name in headers:
            previous = headers[name]
            headers[name] = [*previous, value] if isinstance(previous, list) else [previous, value]
        else:
            headers[name] = value

    query_pairs = parse_qsl(scope.get("query_string", b"").decode("latin-1"), keep_blank_values=True)
    query: dict[str, Any] = {}
    for key, value in query_pairs:
        if key in query:
            previous = query[key]
            query[key] = [*previous, value] if isinstance(previous, list) else [previous, value]
        else:
            query[key] = value

    content_type = str(headers.get("content-type", "")).split(";", 1)[0].strip().lower()
    body_content: Any
    encoding: str
    if content_type == "application/json":
        try:
            body_content = json.loads(body.decode("utf-8"))
            encoding = "json"
        except (UnicodeDecodeError, json.JSONDecodeError):
            body_content, encoding = _text_or_base64(body)
    elif content_type == "application/x-www-form-urlencoded":
        body_content = dict(parse_qsl(body.decode("utf-8", errors="replace"), keep_blank_values=True))
        encoding = "form"
    elif content_type.startswith("text/") or not body:
        body_content, encoding = _text_or_base64(body)
    else:
        body_content, encoding = _text_or_base64(body)

    return {
        "method": scope.get("method", "GET"),
        "path": scope.get("path", "/"),
        "query": query,
        "headers": headers,
        "body": {"encoding": encoding, "truncated": truncated, "content": body_content},
    }


def _text_or_base64(body: bytes) -> tuple[str, str]:
    try:
        return body.decode("utf-8"), "text"
    except UnicodeDecodeError:
        return base64.b64encode(body).decode("ascii"), "base64"
