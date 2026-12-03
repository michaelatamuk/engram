"""Highest migration version shipped on disk."""

from __future__ import annotations

from pathlib import Path

from .baseline import _MIGRATIONS_DIR, BASELINE_VERSION


def latest_version(migrations_dir: Path | None = None) -> int:
    """Highest migration version on disk, at least the baseline."""
    directory = migrations_dir or _MIGRATIONS_DIR
    version = BASELINE_VERSION
    if directory.is_dir():
        for path in directory.glob("[0-9]*.sql"):
            try:
                version = max(version, int(path.name.split("_", 1)[0]))
            except ValueError:
                continue
    return version
