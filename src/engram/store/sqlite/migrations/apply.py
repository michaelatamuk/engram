"""Apply pending migrations under the writer lock."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from ..locks import WRITE_LOCK
from ..meta import meta_set
from .baseline import _MIGRATIONS_DIR, _SCHEMA_PATH, BASELINE_VERSION, MigrationError
from .registry import (
    _checksum,
    _migration_files,
    _migrations_ready,
    _record_migration,
    _registry_rows,
    _schema_version,
)


def _statements(script: str) -> list[str]:
    statements: list[str] = []
    buffer = ""
    for line in script.splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            statement = buffer.strip()
            if statement:
                statements.append(statement)
            buffer = ""
    tail = buffer.strip()
    if tail:
        statements.append(tail)
    return statements


def _apply_one(
    conn: sqlite3.Connection,
    version: int,
    checksum: str,
    path: Path,
) -> None:
    """Apply one migration and record it atomically."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        for statement in _statements(path.read_text(encoding="utf-8")):
            conn.execute(statement)
        _record_migration(conn, version, checksum)
        meta_set(conn, "schema_version", str(version))
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


def _apply_migrations_locked(
    conn: sqlite3.Connection, files: dict[int, Path]
) -> list[int]:
    try:
        return _apply_migrations_locked_inner(conn, files)
    except BaseException:
        if conn.in_transaction:
            conn.rollback()
        raise


def _apply_migrations_locked_inner(
    conn: sqlite3.Connection, files: dict[int, Path]
) -> list[int]:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        "version INTEGER PRIMARY KEY, "
        "checksum TEXT NOT NULL, "
        "applied_at TEXT NOT NULL)"
    )
    rows = _registry_rows(conn)
    current = max([_schema_version(conn), BASELINE_VERSION, *rows])
    if _schema_version(conn) == 0:
        meta_set(conn, "schema_version", str(BASELINE_VERSION))

    baseline = _checksum(_SCHEMA_PATH)
    if rows.get(BASELINE_VERSION) not in (None, baseline):
        raise MigrationError(
            "schema.sql changed after it was applied; add a migration instead"
        )
    if BASELINE_VERSION not in rows:
        _record_migration(conn, BASELINE_VERSION, baseline)
    conn.commit()

    applied: list[int] = []
    for version, path in sorted(files.items()):
        checksum = _checksum(path)
        recorded = rows.get(version)
        if recorded is not None:
            if recorded != checksum:
                raise MigrationError(
                    f"migration {version} changed after it was applied "
                    f"({path.name})"
                )
            continue
        if version <= current:
            # Migrations applied before the registry existed are back-filled
            # with the checksum they have now; later edits are refused.
            _record_migration(conn, version, checksum)
            rows[version] = checksum
            continue
        if conn.in_transaction:
            conn.commit()
        _apply_one(conn, version, checksum, path)
        current = version
        applied.append(version)

    meta_set(conn, "schema_version", str(max(current, BASELINE_VERSION)))
    conn.commit()
    return applied


def apply_migrations(
    conn: sqlite3.Connection, migrations_dir: Path | None = None
) -> list[int]:
    directory = migrations_dir or _MIGRATIONS_DIR
    files = _migration_files(directory)
    if _migrations_ready(conn, files):
        return []
    with WRITE_LOCK:
        # Another thread may have finished the work while we waited.
        if _migrations_ready(conn, files):
            return []
        return _apply_migrations_locked(conn, files)
