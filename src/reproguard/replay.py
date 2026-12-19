"""Load an ASGI app and replay a stored request against it locally."""

from __future__ import annotations

import base64
import copy
import importlib
import json
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

import httpx

from reproguard.bundle import BundleError
from reproguard.middleware import _capture_suppressed


@dataclass(slots=True)
class ReplayResult:
    status_code: int | None
    error: BaseException | None


def load_app(import_string: str) -> Any:
    """Import a module:attribute ASGI application."""
    if ":" not in import_string:
        raise ValueError("app must use module:attribute format, for example main:app")
    module_name, attribute = import_string.split(":", 1)
    if not module_name or not attribute:
        raise ValueError("app must use module:attribute format, for example main:app")
    app = importlib.import_module(module_name)
    for part in attribute.split("."):
        app = getattr(app, part)
    return app


async def replay_bundle(
    bundle: dict[str, Any], app: Any, *, overrides: dict[str, dict[str, Any]] | None = None
) -> ReplayResult:
    """Send a bundle's request to an in-process ASGI app and return its outcome."""
    request = _apply_overrides(bundle["request"], overrides or {})
    ensure_replayable_request(request)
    headers: list[tuple[str, str]] = []
    for name, value in request.get("headers", {}).items():
        for item in value if isinstance(value, list) else [value]:
            if item != "[REDACTED]" and name.lower() != "content-length":
                headers.append((name, str(item)))

    body_info = request.get("body", {})
    body = body_info.get("content", "")
    encoding = body_info.get("encoding", "text")
    if encoding == "json":
        content = json.dumps(body, ensure_ascii=False).encode("utf-8")
    elif encoding == "form":
        content = urlencode(body, doseq=True).encode("utf-8")
    elif encoding == "base64":
        content = base64.b64decode(body)
    elif isinstance(body, str):
        content = body.encode("utf-8")
    else:
        content = b""

    token = _capture_suppressed.set(True)
    try:
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=True)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://reproguard.local"
        ) as client:
            response = await client.request(
                request.get("method", "GET"),
                request.get("path", "/"),
                params=list(request.get("query", {}).items()),
                headers=headers,
                content=content,
            )
            return ReplayResult(status_code=response.status_code, error=None)
    except Exception as exc:
        return ReplayResult(status_code=None, error=exc)
    finally:
        _capture_suppressed.reset(token)


def _apply_overrides(
    request: dict[str, Any], overrides: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    result = copy.deepcopy(request)
    result.setdefault("headers", {})
    result.setdefault("query", {})
    result.setdefault("body", {})
    for category in ("headers", "query"):
        for key, value in overrides.get(category, {}).items():
            result[category][key.lower() if category == "headers" else key] = value
    for dotted_key, value in overrides.get("body", {}).items():
        target = result["body"].get("content")
        parts = dotted_key.split(".")
        for part in parts[:-1]:
            if isinstance(target, dict):
                target = target.setdefault(part, {})
            elif isinstance(target, list) and part.isdecimal() and int(part) < len(target):
                target = target[int(part)]
            else:
                raise BundleError(
                    f"body override {dotted_key!r} does not address an existing value"
                )
        if isinstance(target, dict):
            target[parts[-1]] = value
        elif isinstance(target, list) and parts[-1].isdecimal() and int(parts[-1]) < len(target):
            target[int(parts[-1])] = value
        else:
            raise BundleError(f"body override {dotted_key!r} does not address an existing value")
    return result


def ensure_replayable_request(request: dict[str, Any]) -> None:
    """Reject snapshots whose bodies cannot be faithfully reconstructed."""
    body = request.get("body", {})
    if body.get("truncated"):
        raise BundleError("bundle body was truncated; replay would be incomplete")
    if body.get("encoding") == "unsupported":
        reason = body.get("skipped_reason", "unsupported body encoding")
        raise BundleError(f"bundle body cannot be replayed: {reason}")
