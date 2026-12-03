"""Schema baseline, migration registry and checksums."""

from __future__ import annotations

from .apply import apply_migrations
from .baseline import BASELINE_VERSION, MigrationError, ensure_schema
from .version import latest_version

__all__ = [
    "BASELINE_VERSION",
    "MigrationError",
    "apply_migrations",
    "ensure_schema",
    "latest_version",
]
