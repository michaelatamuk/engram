"""Schema baseline and the entry point that prepares a database."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from ..locks import WRITE_LOCK

_SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schema.sql"
_MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations"

BASELINE_VERSION = 1


class MigrationError(RuntimeError):
    """A migration changed after shipping, or two files claim one version."""


def _baseline_exists(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'meta'"
    ).fetchone()
    return row is not None


def ensure_schema(conn: sqlite3.Connection) -> None:
    if not _baseline_exists(conn):
        with WRITE_LOCK:
            if not _baseline_exists(conn):
                conn.executescript(_SCHEMA_PATH.read_text(encoding="utf-8"))
    # Imported here: apply depends on registry and baseline, so a module-level
    # import would make the baseline <- registry <- apply chain circular.
    from .apply import apply_migrations

    apply_migrations(conn)
