"""Request snapshot helpers for ASGI HTTP scopes."""

from __future__ import annotations

import base64
import json
from typing import Any
from urllib.parse import parse_qsl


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

    query_pairs = parse_qsl(
        scope.get("query_string", b"").decode("latin-1"), keep_blank_values=True
    )
    query = _pairs_to_mapping(query_pairs)

    content_type = str(headers.get("content-type", "")).split(";", 1)[0].strip().lower()
    body_content: Any
    encoding: str
    skipped_reason = None
    if content_type.startswith("multipart/"):
        body_content, encoding = None, "unsupported"
        skipped_reason = "multipart body capture is disabled"
    elif content_type == "application/json":
        try:
            body_content = json.loads(body.decode("utf-8"))
            encoding = "json"
        except (UnicodeDecodeError, json.JSONDecodeError):
            body_content, encoding = _text_or_base64(body)
    elif content_type == "application/x-www-form-urlencoded":
        body_content = _pairs_to_mapping(
            parse_qsl(body.decode("utf-8", errors="replace"), keep_blank_values=True)
        )
        encoding = "form"
    elif content_type.startswith("text/") or not body:
        body_content, encoding = _text_or_base64(body)
    else:
        body_content, encoding = _text_or_base64(body)

    body_snapshot = {"encoding": encoding, "truncated": truncated, "content": body_content}
    if skipped_reason:
        body_snapshot["skipped_reason"] = skipped_reason
    return {
        "method": scope.get("method", "GET"),
        "path": scope.get("path", "/"),
        "query": query,
        "headers": headers,
        "body": body_snapshot,
    }


def _text_or_base64(body: bytes) -> tuple[str, str]:
    try:
        return body.decode("utf-8"), "text"
    except UnicodeDecodeError:
        return base64.b64encode(body).decode("ascii"), "base64"


def _pairs_to_mapping(pairs: list[tuple[str, str]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            previous = result[key]
            result[key] = [*previous, value] if isinstance(previous, list) else [previous, value]
        else:
            result[key] = value
    return result
