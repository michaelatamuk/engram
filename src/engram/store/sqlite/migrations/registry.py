"""Migration discovery, registry rows and checksums."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

from ..clock import utc_now
from ..meta import meta_get
from .baseline import _SCHEMA_PATH, BASELINE_VERSION, MigrationError


def _checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _migration_files(directory: Path) -> dict[int, Path]:
    files: dict[int, Path] = {}
    if not directory.is_dir():
        return files
    for path in sorted(directory.glob("[0-9]*.sql")):
        try:
            version = int(path.name.split("_", 1)[0])
        except ValueError:
            continue
        if version in files:
            raise MigrationError(
                f"migration version {version} is declared twice: "
                f"{files[version].name} and {path.name}"
            )
        files[version] = path
    return files


def _schema_version(conn: sqlite3.Connection) -> int:
    return int(meta_get(conn, "schema_version") or 0)


def _registry_exists(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' "
        "AND name = 'schema_migrations'"
    ).fetchone()
    return row is not None


def _registry_rows(conn: sqlite3.Connection) -> dict[int, str]:
    if not _registry_exists(conn):
        return {}
    return {
        int(row["version"]): str(row["checksum"])
        for row in conn.execute("SELECT version, checksum FROM schema_migrations")
    }


def _migrations_ready(
    conn: sqlite3.Connection, files: dict[int, Path]
) -> bool:
    """True when every shipped file is recorded and nothing is pending.

    Raises :class:`MigrationError` as soon as a recorded checksum differs, so a
    rewritten migration is refused even on a read-mostly connection.
    """
    rows = _registry_rows(conn)
    if not rows:
        return False

    baseline = _checksum(_SCHEMA_PATH)
    if BASELINE_VERSION in rows and rows[BASELINE_VERSION] != baseline:
        raise MigrationError(
            "schema.sql changed after it was applied; add a migration instead"
        )
    if rows.get(BASELINE_VERSION) != baseline:
        return False

    current = _schema_version(conn)
    for version, path in files.items():
        recorded = rows.get(version)
        if recorded is None:
            return False
        if recorded != _checksum(path):
            raise MigrationError(
                f"migration {version} changed after it was applied "
                f"({path.name})"
            )
        if version > current:
            return False
    return current >= BASELINE_VERSION


def _record_migration(
    conn: sqlite3.Connection, version: int, checksum: str
) -> None:
    conn.execute(
        "INSERT INTO schema_migrations(version, checksum, applied_at) "
        "VALUES (?, ?, ?)",
        (version, checksum, utc_now()),
    )
