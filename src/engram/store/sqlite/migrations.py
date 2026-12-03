"""Schema baseline, migration registry and checksums."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

from .clock import utc_now
from .locks import WRITE_LOCK
from .meta import meta_get, meta_set

_SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schema.sql"
_MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "migrations"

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
    apply_migrations(conn)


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
