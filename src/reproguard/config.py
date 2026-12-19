"""Configuration for ReproGuard's ASGI middleware."""

import re
from dataclasses import dataclass, field
from pathlib import Path
from re import Pattern


@dataclass(slots=True)
class ReproGuardConfig:
    output_dir: Path | str = ".reproguard/bundles"
    app_version: str = "unknown"
    max_body_bytes: int = 64 * 1024
    max_bundles: int | None = None
    extra_keys: tuple[str, ...] = field(default_factory=tuple)
    extra_patterns: tuple[Pattern[str] | str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if self.max_body_bytes < 0:
            raise ValueError("max_body_bytes must be non-negative")
        if self.max_bundles is not None and self.max_bundles < 1:
            raise ValueError("max_bundles must be at least 1")
        self.output_dir = Path(self.output_dir)
        self.extra_keys = tuple(self.extra_keys)
        self.extra_patterns = tuple(
            re.compile(pattern) if isinstance(pattern, str) else pattern
            for pattern in self.extra_patterns
        )
