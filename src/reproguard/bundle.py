"""Versioned JSON bundle creation and local storage helpers."""

from __future__ import annotations

import json
import os
import re
import stat
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
_BUNDLE_SUFFIX = ".json"
_ID_PATTERN = re.compile(r"^[0-9a-f]{6}$")


class BundleError(ValueError):
    """Raised when a bundle is malformed or unsupported."""


def new_bundle(
    *,
    request: dict[str, Any],
    error: dict[str, Any],
    app_version: str = "unknown",
    git_sha: str | None = None,
    framework: str = "unknown",
    redacted_fields: int = 0,
    captured_at: datetime | None = None,
) -> dict[str, Any]:
    """Create a schema-v1 bundle. Callers must redact data before creating it."""
    timestamp = captured_at or datetime.now(timezone.utc)
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    bundle: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "bundle_id": uuid.uuid4().hex[:6],
        "captured_at": timestamp.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        "app": {
            "version": app_version,
            "git_sha": git_sha,
            "python": _python_version(),
            "framework": framework,
            "reproguard": _package_version(),
        },
        "request": request,
        "error": error,
        "redaction": {
            "applied": True,
            "fields_redacted": redacted_fields,
            "rules_version": 1,
        },
    }
    validate_bundle(bundle)
    return bundle


def save_bundle(bundle: dict[str, Any], output_dir: str | Path) -> Path:
    """Atomically write a validated bundle and return its path."""
    validate_bundle(bundle)
    directory = Path(output_dir)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    bundle_id = str(bundle["bundle_id"])
    timestamp = str(bundle["captured_at"]).replace(":", "-")
    destination = directory / f"{timestamp}_{bundle_id}{_BUNDLE_SUFFIX}"
    fd, temporary_name = tempfile.mkstemp(prefix=".reproguard-", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            if os.name == "posix":
                os.fchmod(stream.fileno(), stat.S_IRUSR | stat.S_IWUSR)
            json.dump(bundle, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, destination)
    except Exception:
        try:
            os.unlink(temporary_name)
        except OSError:
            pass
        raise
    return destination


def load_bundle(path: str | Path) -> dict[str, Any]:
    """Load and validate a bundle from a JSON file."""
    try:
        with Path(path).open("r", encoding="utf-8") as stream:
            bundle = json.load(stream)
    except (OSError, json.JSONDecodeError) as exc:
        raise BundleError(f"could not read bundle: {exc}") from exc
    validate_bundle(bundle)
    return bundle


def find_bundle(bundle_id: str, bundles_dir: str | Path = ".reproguard/bundles") -> Path:
    """Resolve a six-character bundle ID, rejecting ambiguous and invalid IDs."""
    if not _ID_PATTERN.fullmatch(bundle_id):
        raise BundleError("bundle ID must be six lowercase hexadecimal characters")
    matches = [
        path for path in Path(bundles_dir).glob(f"*_{bundle_id}{_BUNDLE_SUFFIX}") if path.is_file()
    ]
    if not matches:
        raise BundleError(f"bundle not found: {bundle_id}")
    if len(matches) > 1:
        raise BundleError(f"bundle ID is ambiguous: {bundle_id}")
    return matches[0]


def prune_bundles(bundles_dir: str | Path, *, keep: int) -> list[Path]:
    """Delete the oldest regular JSON bundles until at most ``keep`` remain."""
    if keep < 1:
        raise ValueError("keep must be at least 1")
    directory = Path(bundles_dir)
    if not directory.exists():
        return []
    candidates = [
        path for path in directory.glob("*.json") if path.is_file() and not path.is_symlink()
    ]
    candidates.sort(key=lambda path: (path.stat().st_mtime_ns, path.name), reverse=True)
    removed: list[Path] = []
    for path in candidates[keep:]:
        path.unlink()
        removed.append(path)
    return removed


def validate_bundle(bundle: Any) -> None:
    """Validate the stable outer shape of a v1 bundle."""
    required = {
        "schema_version",
        "bundle_id",
        "captured_at",
        "app",
        "request",
        "error",
        "redaction",
    }
    if not isinstance(bundle, dict) or not required.issubset(bundle):
        raise BundleError("bundle is missing required top-level fields")
    if bundle["schema_version"] != SCHEMA_VERSION:
        raise BundleError(f"unsupported schema version: {bundle['schema_version']!r}")
    if not isinstance(bundle["bundle_id"], str) or not _ID_PATTERN.fullmatch(bundle["bundle_id"]):
        raise BundleError("bundle_id must be six lowercase hexadecimal characters")
    if not isinstance(bundle["captured_at"], str):
        raise BundleError("captured_at must be a string")
    for key in ("app", "request", "error", "redaction"):
        if not isinstance(bundle[key], dict):
            raise BundleError(f"{key} must be an object")
    if bundle["redaction"].get("applied") is not True:
        raise BundleError("refusing bundle without successful redaction")


def _python_version() -> str:
    import platform

    return platform.python_version()


def _package_version() -> str:
    from reproguard import __version__

    return __version__
