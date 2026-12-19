"""Pure ASGI middleware that records redacted snapshots for unhandled errors."""

from __future__ import annotations

import logging
import traceback
from collections import deque
from contextvars import ContextVar
from typing import Any

from reproguard.bundle import new_bundle, prune_bundles, save_bundle
from reproguard.capture import request_snapshot
from reproguard.config import ReproGuardConfig
from reproguard.redact import contains_unredacted_sensitive_data, redact

logger = logging.getLogger("reproguard")
_capture_suppressed: ContextVar[bool] = ContextVar("reproguard_capture_suppressed", default=False)


class ReproGuardMiddleware:
    """Capture unhandled HTTP exceptions while preserving application behavior."""

    def __init__(
        self,
        app,
        *,
        output_dir: str = ".reproguard/bundles",
        app_version: str = "unknown",
        max_body_bytes: int = 64 * 1024,
        max_bundles: int | None = None,
        extra_keys: tuple[str, ...] = (),
        extra_patterns: tuple = (),
    ) -> None:
        self.app = app
        self.config = ReproGuardConfig(
            output_dir=output_dir,
            app_version=app_version,
            max_body_bytes=max_body_bytes,
            max_bundles=max_bundles,
            extra_keys=extra_keys,
            extra_patterns=extra_patterns,
        )

    async def __call__(self, scope: dict[str, Any], receive, send) -> None:
        if _capture_suppressed.get():
            await self.app(scope, receive, send)
            return
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        captured = bytearray()
        pending_messages: deque[dict[str, Any]] = deque()
        truncated = False
        body_complete = False
        bytes_seen = 0

        # Read a bounded prefix before entering the app, so exceptions raised before
        # the handler consumes the body can still produce a useful snapshot.
        while not body_complete and bytes_seen <= self.config.max_body_bytes:
            message = await receive()
            pending_messages.append(message)
            if message["type"] != "http.request":
                truncated = True
                break
            chunk = message.get("body", b"")
            bytes_seen += len(chunk)
            remaining = self.config.max_body_bytes - len(captured)
            if remaining > 0:
                captured.extend(chunk[:remaining])
            if bytes_seen > self.config.max_body_bytes:
                truncated = True
                break
            body_complete = not message.get("more_body", False)

        async def replay_receive():
            if pending_messages:
                return pending_messages.popleft()
            return await receive()

        try:
            await self.app(scope, replay_receive, send)
        except BaseException as error:
            try:
                self._capture(scope, bytes(captured), truncated, error)
            except Exception:
                # Observability must never replace or mask the application's exception.
                logger.warning(
                    "crash capture skipped because snapshot handling failed", exc_info=True
                )
            raise

    def _capture(
        self, scope: dict[str, Any], body: bytes, truncated: bool, error: BaseException
    ) -> None:
        snapshot = request_snapshot(scope, body, truncated=truncated)
        safe_request, redacted_count = redact(
            snapshot,
            extra_keys=self.config.extra_keys,
            extra_patterns=self.config.extra_patterns,
        )
        frames = traceback.extract_tb(error.__traceback__)
        error_data = {
            "type": type(error).__name__,
            "message": str(error),
            "traceback": [
                {
                    "file": frame.filename,
                    "line": frame.lineno,
                    "func": frame.name,
                    "code": frame.line,
                }
                for frame in frames
            ],
        }
        safe_error, error_redactions = redact(
            error_data,
            extra_keys=self.config.extra_keys,
            extra_patterns=self.config.extra_patterns,
        )
        if contains_unredacted_sensitive_data(
            {"request": safe_request, "error": safe_error},
            extra_keys=self.config.extra_keys,
            extra_patterns=self.config.extra_patterns,
        ):
            raise ValueError("redaction verification failed; refusing to write bundle")
        bundle = new_bundle(
            request=safe_request,
            error=safe_error,
            app_version=self.config.app_version,
            framework=str(scope.get("asgi", {}).get("version", "ASGI")),
            redacted_fields=redacted_count + error_redactions,
        )
        save_bundle(bundle, self.config.output_dir)
        if self.config.max_bundles is not None:
            try:
                prune_bundles(self.config.output_dir, keep=self.config.max_bundles)
            except OSError:
                logger.warning("bundle retention failed; captured bundle was saved", exc_info=True)
        logger.info("crash captured -> bundle %s (%s)", bundle["bundle_id"], type(error).__name__)
