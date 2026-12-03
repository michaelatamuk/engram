"""SQLite storage: connection, schema, and the statements we need."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_SCHEMA_PATH = Path(__file__).with_name("schema.sql")
_MIGRATIONS_DIR = Path(__file__).with_name("migrations")
BASELINE_VERSION = 1

# One writer at a time inside this process. WAL keeps readers concurrent; this
# lock stops ThreadingHTTPServer and FastAPI worker threads from racing into
# SQLITE_BUSY before SQLite has to arbitrate. It is reentrant because a write
# may open another connection on the same thread (for example an ingest).
_WRITE_LOCK = threading.RLock()

_WRITE_KEYWORDS = frozenset(
    {
        "ALTER",
        "ANALYZE",
        "ATTACH",
        "BEGIN",
        "COMMIT",
        "CREATE",
        "DELETE",
        "DETACH",
        "DROP",
        "END",
        "INSERT",
        "REINDEX",
        "RELEASE",
        "REPLACE",
        "ROLLBACK",
        "SAVEPOINT",
        "UPDATE",
        "VACUUM",
    }
)


class MigrationError(RuntimeError):
    """A migration changed after shipping, or two files claim one version."""


def _leading_keyword(sql: str) -> str:
    text = sql
    while True:
        text = text.lstrip()
        if text.startswith("--"):
            newline = text.find("\n")
            text = "" if newline < 0 else text[newline + 1 :]
            continue
        if text.startswith("/*"):
            end = text.find("*/")
            text = "" if end < 0 else text[end + 2 :]
            continue
        break
    match = re.match(r"[A-Za-z_]+", text)
    return match.group(0).upper() if match else ""


def _is_mutation(sql: str) -> bool:
    return _leading_keyword(sql) in _WRITE_KEYWORDS


class _Connection(sqlite3.Connection):
    """A connection that holds the process-wide writer lock while mutating.

    Reads never take the lock, so they stay concurrent. Writes take it on the
    first mutating statement and give it back on commit, rollback or close,
    which makes an implicit transaction span exactly the locked window.
    """

    _holds_write_lock = False

    def _start_write(self) -> None:
        if not self._holds_write_lock:
            _WRITE_LOCK.acquire()
            self._holds_write_lock = True

    def _finish_write(self) -> None:
        if self._holds_write_lock:
            self._holds_write_lock = False
            _WRITE_LOCK.release()

    def execute(self, sql: str, parameters: Any = (), /) -> sqlite3.Cursor:
        mutating = _is_mutation(sql)
        if mutating:
            self._start_write()
        try:
            cursor = super().execute(sql, parameters)
        except BaseException:
            if mutating and not self.in_transaction:
                self._finish_write()
            raise
        if mutating and not self.in_transaction:
            self._finish_write()
        return cursor

    def executemany(self, sql: str, parameters: Any, /) -> sqlite3.Cursor:
        mutating = _is_mutation(sql)
        if mutating:
            self._start_write()
        try:
            cursor = super().executemany(sql, parameters)
        except BaseException:
            if mutating and not self.in_transaction:
                self._finish_write()
            raise
        if mutating and not self.in_transaction:
            self._finish_write()
        return cursor

    def executescript(self, sql_script: str, /) -> sqlite3.Cursor:
        self._start_write()
        try:
            cursor = super().executescript(sql_script)
        except BaseException:
            if not self.in_transaction:
                self._finish_write()
            raise
        if not self.in_transaction:
            self._finish_write()
        return cursor

    def commit(self) -> None:
        try:
            super().commit()
        finally:
            if not self.in_transaction:
                self._finish_write()

    def rollback(self) -> None:
        try:
            super().rollback()
        finally:
            if not self.in_transaction:
                self._finish_write()

    def close(self) -> None:
        try:
            super().close()
        finally:
            self._finish_write()


@contextmanager
def writing(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Run one write transaction under the process-wide writer queue.

    Use this when several statements must commit together. Plain single
    statements are already serialised by :class:`_Connection`.
    """
    with _WRITE_LOCK:
        own_transaction = not conn.in_transaction
        if own_transaction:
            conn.execute("BEGIN IMMEDIATE")
        try:
            yield conn
            if own_transaction:
                conn.commit()
        except BaseException:
            if own_transaction:
                conn.rollback()
            raise


def _connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, factory=_Connection)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA synchronous=NORMAL")
        # Switching journal mode needs a moment of exclusivity. Serialise the
        # switch in-process and leave already-WAL databases alone.
        mode = conn.execute("PRAGMA journal_mode").fetchone()
        if mode is None or str(mode[0]).lower() != "wal":
            with _WRITE_LOCK:
                conn.execute("PRAGMA journal_mode=WAL")
    except BaseException:
        conn.close()
        raise
    return conn


def connect(db_path: Path) -> sqlite3.Connection:
    conn = _connect(db_path)
    try:
        _ensure_schema(conn)
    except Exception:
        conn.close()
        raise
    return conn


def _baseline_exists(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'meta'"
    ).fetchone()
    return row is not None


def _ensure_schema(conn: sqlite3.Connection) -> None:
    if not _baseline_exists(conn):
        with _WRITE_LOCK:
            if not _baseline_exists(conn):
                conn.executescript(_SCHEMA_PATH.read_text(encoding="utf-8"))
    apply_migrations(conn)


def _checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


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
        (version, checksum, _utc_now()),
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
    with _WRITE_LOCK:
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


# ---------------------------------------------------------------- meta
def meta_get(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def meta_set(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO meta(key, value) VALUES(?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, str(value)),
    )


def reset(conn: sqlite3.Connection) -> None:
    """Drop derived data only; durable tables and the schema version stay.

    See ADR-0001: knowledge that is not derivable (events, revisions,
    highlights, proposals) must survive a rebuild.
    """
    for table in ("vectors", "chunks_fts", "chunks", "files"):
        conn.execute(f"DELETE FROM {table}")
    # The fingerprint describes the index that no longer exists.
    conn.execute("DELETE FROM meta WHERE key = 'embed_model'")
    conn.commit()


def counts(conn: sqlite3.Connection) -> dict[str, int]:
    def one(sql: str) -> int:
        return conn.execute(sql).fetchone()[0]

    return {
        "files": one("SELECT COUNT(*) FROM files"),
        "chunks": one("SELECT COUNT(*) FROM chunks"),
        "vectors": one("SELECT COUNT(*) FROM vectors"),
    }


# --------------------------------------------------------------- files
def find_file(conn: sqlite3.Connection, path: str) -> sqlite3.Row | None:
    return conn.execute("SELECT id, sha FROM files WHERE path = ?", (path,)).fetchone()


def save_file(
    conn: sqlite3.Connection,
    path: str,
    mtime: float,
    sha: str,
    created: str | None = None,
) -> tuple[int, bool]:
    """Insert or update a file row. Returns ``(id, created)``."""
    row = find_file(conn, path)
    if row:
        conn.execute(
            "UPDATE files SET mtime = ?, sha = ?, created = ? WHERE id = ?",
            (mtime, sha, created, row["id"]),
        )
        return int(row["id"]), False

    cursor = conn.execute(
        "INSERT INTO files(path, mtime, sha, created) VALUES (?, ?, ?, ?)",
        (path, mtime, sha, created),
    )
    if cursor.lastrowid is None:
        raise RuntimeError("sqlite did not return a row id for the new file")
    return int(cursor.lastrowid), True


def replace_tags(
    conn: sqlite3.Connection, file_id: int, tags: tuple[str, ...]
) -> None:
    conn.execute("DELETE FROM tags WHERE file_id = ?", (file_id,))
    for tag in tags:
        conn.execute(
            "INSERT OR IGNORE INTO tags(file_id, tag) VALUES (?, ?)", (file_id, tag)
        )


# -------------------------------------------------------------- chunks
def drop_chunks(conn: sqlite3.Connection, file_id: int) -> int:
    ids = [row[0] for row in conn.execute(
        "SELECT id FROM chunks WHERE file_id = ?", (file_id,)
    )]
    for chunk_id in ids:
        conn.execute("DELETE FROM chunks_fts WHERE rowid = ?", (chunk_id,))
        conn.execute("DELETE FROM vectors WHERE chunk_id = ?", (chunk_id,))
    conn.execute("DELETE FROM chunks WHERE file_id = ?", (file_id,))
    return len(ids)


def all_files(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT id, path, sha FROM files").fetchall()


def delete_file(conn: sqlite3.Connection, file_id: int) -> None:
    """Remove a file and everything derived from it. FTS has no FK, so it goes first."""
    drop_chunks(conn, file_id)
    conn.execute("DELETE FROM files WHERE id = ?", (file_id,))


def add_chunk(
    conn: sqlite3.Connection,
    file_id: int,
    order: int,
    heading: str,
    text: str,
    fingerprint: int = 0,
    start_off: int | None = None,
    end_off: int | None = None,
    highlight_id: int | None = None,
) -> int:
    cursor = conn.execute(
        "INSERT INTO chunks(file_id, ord, heading, text, simhash, start_off, "
        "end_off, highlight_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            file_id,
            order,
            heading,
            text,
            fingerprint,
            start_off,
            end_off,
            highlight_id,
        ),
    )
    if cursor.lastrowid is None:
        raise RuntimeError("sqlite did not return a row id for the new chunk")
    chunk_id = int(cursor.lastrowid)
    conn.execute(
        "INSERT INTO chunks_fts(rowid, text, heading) VALUES (?, ?, ?)",
        (chunk_id, text, heading),
    )
    return chunk_id


def load_hits(conn: sqlite3.Connection, chunk_ids: Sequence[int]) -> list[sqlite3.Row]:
    if not chunk_ids:
        return []
    placeholders = ",".join("?" * len(chunk_ids))
    return conn.execute(
        f"""
        SELECT c.id, c.heading, c.text, c.simhash, c.start_off, c.end_off, f.path
        FROM chunks c
        JOIN files f ON f.id = c.file_id
        WHERE c.id IN ({placeholders})
        """,
        list(chunk_ids),
    ).fetchall()


def fts_search(conn: sqlite3.Connection, query: str, limit: int) -> list[int]:
    rows = conn.execute(
        "SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH ? "
        "ORDER BY bm25(chunks_fts) LIMIT ?",
        (query, limit),
    ).fetchall()
    return [row[0] for row in rows]


# ------------------------------------------------------------- vectors
def put_vector(
    conn: sqlite3.Connection, chunk_id: int, dim: int, blob: bytes
) -> None:
    conn.execute(
        "INSERT INTO vectors(chunk_id, dim, data) VALUES (?, ?, ?)",
        (chunk_id, dim, blob),
    )


def all_vectors(
    conn: sqlite3.Connection,
) -> tuple[tuple[int, int], list[tuple[int, int, bytes]]]:
    """Every stored vector plus a cheap stamp for cache invalidation."""
    count, top = conn.execute(
        "SELECT COUNT(*), COALESCE(MAX(chunk_id), 0) FROM vectors"
    ).fetchone()
    rows = conn.execute(
        """
        SELECT v.chunk_id, c.file_id, v.data
        FROM vectors v
        JOIN chunks c ON c.id = v.chunk_id
        ORDER BY v.chunk_id
        """
    ).fetchall()
    return (count, top), [(row[0], row[1], row[2]) for row in rows]


def file_ids_for(
    conn: sqlite3.Connection,
    path: str | None = None,
    tags: tuple[str, ...] = (),
    after: str | None = None,
    before: str | None = None,
) -> set[int] | None:
    """Files matching structured filters, or None when there are none."""
    clauses: list[str] = []
    params: list[object] = []

    if path:
        clauses.append("path LIKE ?")
        params.append(f"%{path}%")
    if after:
        clauses.append("COALESCE(created, '') >= ?")
        params.append(after)
    if before:
        clauses.append("COALESCE(created, '') <= ?")
        params.append(before)
    for tag in tags:
        clauses.append(
            "EXISTS (SELECT 1 FROM tags t WHERE t.file_id = files.id AND t.tag = ?)"
        )
        params.append(tag)

    if not clauses:
        return None

    sql = "SELECT id FROM files WHERE " + " AND ".join(clauses)
    return {row[0] for row in conn.execute(sql, params)}


def chunks_with_term(
    conn: sqlite3.Connection,
    term: str,
    file_ids: set[int] | None = None,
    limit: int = 5000,
) -> list[sqlite3.Row]:
    """Chunks containing the literal term, for exhaustive match counting."""
    sql = """
        SELECT c.id, c.heading, c.text, f.path
        FROM chunks c
        JOIN files f ON f.id = c.file_id
        WHERE instr(lower(c.text), lower(?)) > 0
    """
    params: list[object] = [term]

    if file_ids is not None:
        if not file_ids:
            return []
        sql += f" AND c.file_id IN ({','.join('?' * len(file_ids))})"
        params.extend(file_ids)

    sql += " ORDER BY f.path, c.ord LIMIT ?"
    params.append(limit)
    return conn.execute(sql, params).fetchall()


# ------------------------------------------------------------ captures
def find_capture(conn: sqlite3.Connection, content_sha: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT content_sha, path, created FROM captures WHERE content_sha = ?",
        (content_sha,),
    ).fetchone()


def save_capture(
    conn: sqlite3.Connection, content_sha: str, path: str, created: str
) -> None:
    conn.execute(
        "INSERT INTO captures(content_sha, path, created) VALUES (?, ?, ?) "
        "ON CONFLICT(content_sha) DO UPDATE SET path = excluded.path, "
        "created = excluded.created",
        (content_sha, path, created),
    )


# --------------------------------------------------------------- memory
def add_event(
    conn: sqlite3.Connection, ts: str, kind: str, ref: str, payload: str = "{}"
) -> None:
    conn.execute(
        "INSERT INTO events(ts, kind, ref, payload) VALUES (?, ?, ?, ?)",
        (ts, kind, ref, payload),
    )


def recent_events(conn: sqlite3.Connection, limit: int = 20) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT ts, kind, ref FROM events ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()


def upsert_entity(
    conn: sqlite3.Connection, name: str, display: str, kind: str = "term"
) -> int:
    row = conn.execute("SELECT id FROM entities WHERE name = ?", (name,)).fetchone()
    if row is not None:
        return int(row["id"])

    cursor = conn.execute(
        "INSERT INTO entities(name, display, kind) VALUES (?, ?, ?)",
        (name, display, kind),
    )
    if cursor.lastrowid is None:
        raise RuntimeError("sqlite did not return a row id for the new entity")
    return int(cursor.lastrowid)


def clear_memory(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM mentions")
    conn.execute("DELETE FROM entities")


def replace_mentions(
    conn: sqlite3.Connection, path: str, entries: list[tuple[int, str, str | None]]
) -> None:
    conn.execute("DELETE FROM mentions WHERE path = ?", (path,))
    for entity_id, snippet, created in entries:
        conn.execute(
            "INSERT OR IGNORE INTO mentions(entity_id, path, snippet, created) "
            "VALUES (?, ?, ?, ?)",
            (entity_id, path, snippet, created),
        )


def entity_row(conn: sqlite3.Connection, name: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM entities WHERE name = ?", (name,)).fetchone()


def entity_mentions(conn: sqlite3.Connection, name: str) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT m.path, m.snippet, m.created
        FROM mentions m
        JOIN entities e ON e.id = m.entity_id
        WHERE e.name = ?
        ORDER BY COALESCE(m.created, ''), m.path
        """,
        (name,),
    ).fetchall()


def all_entities(conn: sqlite3.Connection, limit: int = 50) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT name, display, kind, salience, pinned FROM entities "
        "ORDER BY salience DESC, display ASC LIMIT ?",
        (limit,),
    ).fetchall()


def set_salience(conn: sqlite3.Connection, entity_id: int, value: float) -> None:
    conn.execute("UPDATE entities SET salience = ? WHERE id = ?", (value, entity_id))


def entity_pinned(conn: sqlite3.Connection, entity_id: int) -> bool:
    row = conn.execute(
        "SELECT pinned FROM entities WHERE id = ?", (entity_id,)
    ).fetchone()
    return bool(row["pinned"]) if row else False


def set_pinned(conn: sqlite3.Connection, name: str, pinned: bool) -> None:
    conn.execute(
        "UPDATE entities SET pinned = ? WHERE name = ?", (1 if pinned else 0, name)
    )


def path_salience(conn: sqlite3.Connection) -> dict[str, float]:
    rows = conn.execute(
        "SELECT m.path, MAX(e.salience) AS value FROM mentions m "
        "JOIN entities e ON e.id = m.entity_id GROUP BY m.path"
    ).fetchall()
    return {row["path"]: float(row["value"]) for row in rows}


# ---------------------------------------------------------------- links
def replace_links(
    conn: sqlite3.Connection,
    src: str,
    links: list[tuple[str, str | None, str | None]],
) -> None:
    conn.execute("DELETE FROM links WHERE src = ?", (src,))
    for dst, anchor, alias in links:
        conn.execute(
            "INSERT OR IGNORE INTO links(src, dst, anchor, alias) VALUES (?, ?, ?, ?)",
            (src, dst, anchor, alias),
        )


def links_to(conn: sqlite3.Connection, targets: set[str]) -> list[sqlite3.Row]:
    if not targets:
        return []
    placeholders = ",".join("?" * len(targets))
    return conn.execute(
        f"SELECT src, dst, alias FROM links WHERE dst IN ({placeholders}) "
        "ORDER BY src",
        list(targets),
    ).fetchall()


def links_from(conn: sqlite3.Connection, src: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT dst, anchor, alias FROM links WHERE src = ? ORDER BY dst", (src,)
    ).fetchall()


def all_links(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT src, dst, alias FROM links ORDER BY src, dst").fetchall()


def rename_link_target(
    conn: sqlite3.Connection, old: str, new: str
) -> int:
    cursor = conn.execute("UPDATE links SET dst = ? WHERE dst = ?", (new, old))
    return cursor.rowcount


# ------------------------------------------------------------ revisions
def add_revision(
    conn: sqlite3.Connection, path: str, sha: str, content: str, created: str
) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO revisions(path, sha, content, created) VALUES (?, ?, ?, ?)",
        (path, sha, content, created),
    )


def revisions(conn: sqlite3.Connection, path: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT sha, created FROM revisions WHERE path = ? ORDER BY id DESC",
        (path,),
    ).fetchall()


def revision_content(
    conn: sqlite3.Connection, path: str, sha: str
) -> str | None:
    row = conn.execute(
        "SELECT content FROM revisions WHERE path = ? AND sha = ?", (path, sha)
    ).fetchone()
    return row["content"] if row else None


def prune_revisions(conn: sqlite3.Connection, path: str, keep: int) -> None:
    conn.execute(
        """
        DELETE FROM revisions
        WHERE path = ? AND id NOT IN (
          SELECT id FROM revisions WHERE path = ? ORDER BY id DESC LIMIT ?
        )
        """,
        (path, path, keep),
    )


# ----------------------------------------------------------- proposals
def add_proposal(
    conn: sqlite3.Connection,
    signature: str,
    kind: str,
    payload: str,
    evidence: str,
    model: str,
    created: str,
) -> bool:
    """Insert unless this exact proposal was seen before, accepted or rejected."""
    cursor = conn.execute(
        "INSERT OR IGNORE INTO proposals(signature, kind, payload, evidence, model, created) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (signature, kind, payload, evidence, model, created),
    )
    return cursor.rowcount > 0


def pending_proposals(conn: sqlite3.Connection, limit: int = 50) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM proposals WHERE status = 'pending' ORDER BY id LIMIT ?",
        (limit,),
    ).fetchall()


def proposal(conn: sqlite3.Connection, proposal_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM proposals WHERE id = ?", (proposal_id,)
    ).fetchone()


def set_proposal_status(
    conn: sqlite3.Connection, proposal_id: int, status: str
) -> None:
    conn.execute(
        "UPDATE proposals SET status = ? WHERE id = ?", (status, proposal_id)
    )


# --------------------------------------------------------- resurfacing
def log_query(
    conn: sqlite3.Connection,
    ts: str,
    text: str,
    kind: str,
    result_count: int,
) -> None:
    conn.execute(
        "INSERT INTO queries(ts, text, kind, result_count) VALUES (?, ?, ?, ?)",
        (ts, text, kind, result_count),
    )


def zero_result_queries(
    conn: sqlite3.Connection, since: str, limit: int = 10
) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT text, MAX(ts) AS ts, COUNT(*) AS attempts
        FROM queries
        WHERE result_count = 0 AND ts >= ? AND text <> ''
        GROUP BY text
        ORDER BY attempts DESC, ts DESC
        LIMIT ?
        """,
        (since, limit),
    ).fetchall()


def events_since(conn: sqlite3.Connection, since: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT ts, kind, ref FROM events WHERE ts >= ? ORDER BY ts DESC",
        (since,),
    ).fetchall()


def record_view(conn: sqlite3.Connection, path: str, ts: str) -> None:
    conn.execute(
        "INSERT INTO note_views(path, ts, count) VALUES (?, ?, 1) "
        "ON CONFLICT(path) DO UPDATE SET ts = excluded.ts, count = count + 1",
        (path, ts),
    )


def viewed_paths(conn: sqlite3.Connection, since: str) -> set[str]:
    rows = conn.execute(
        "SELECT path FROM note_views WHERE ts >= ?", (since,)
    ).fetchall()
    return {row["path"] for row in rows}


def add_saved_search(
    conn: sqlite3.Connection, name: str, query: str, created: str
) -> None:
    conn.execute(
        "INSERT INTO saved_searches(name, query, created) VALUES (?, ?, ?) "
        "ON CONFLICT(name) DO UPDATE SET query = excluded.query",
        (name, query, created),
    )


def saved_searches(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, name, query, created, last_run, frequency, last_research "
        "FROM saved_searches ORDER BY name"
    ).fetchall()


def remove_saved_search(conn: sqlite3.Connection, name: str) -> int:
    return conn.execute("DELETE FROM saved_searches WHERE name = ?", (name,)).rowcount


def touch_saved_search(conn: sqlite3.Connection, search_id: int, ts: str) -> None:
    conn.execute(
        "UPDATE saved_searches SET last_run = ? WHERE id = ?", (ts, search_id)
    )


# ------------------------------------------------------------ feedback
def add_feedback(
    conn: sqlite3.Connection,
    ts: str,
    question: str,
    useful: bool,
    sources: str,
) -> None:
    conn.execute(
        "INSERT INTO feedback(ts, question, useful, sources) VALUES (?, ?, ?, ?)",
        (ts, question, 1 if useful else 0, sources),
    )


def useful_questions(conn: sqlite3.Connection, limit: int = 200) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT question, sources FROM feedback WHERE useful = 1 "
        "ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()


# ------------------------------------------------------------- highlights
def add_highlight(
    conn: sqlite3.Connection,
    path: str,
    quote: str,
    start_off: int | None,
    end_off: int | None,
    comment: str,
    created: str,
    color: str = "amber",
    page: int | None = None,
    rects: str | None = None,
) -> int:
    cursor = conn.execute(
        "INSERT INTO highlights(path, quote, start_off, end_off, comment, "
        "created, color, page, rects) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (path, quote, start_off, end_off, comment, created, color, page, rects),
    )
    return int(cursor.lastrowid or 0)


def highlights_for(conn: sqlite3.Connection, path: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, path, quote, start_off, end_off, comment, created, "
        "color, orphaned, page, rects "
        "FROM highlights WHERE path = ? ORDER BY id DESC",
        (path,),
    ).fetchall()


def highlight(conn: sqlite3.Connection, highlight_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT id, path, quote, start_off, end_off, comment, created, "
        "color, orphaned, page, rects FROM highlights WHERE id = ?",
        (highlight_id,),
    ).fetchone()


def all_highlights(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, path, quote, start_off, end_off, comment, created, "
        "color, orphaned, page, rects FROM highlights ORDER BY id DESC"
    ).fetchall()


def update_highlight_anchor(
    conn: sqlite3.Connection,
    highlight_id: int,
    start_off: int | None,
    end_off: int | None,
    orphaned: bool,
) -> None:
    conn.execute(
        "UPDATE highlights SET start_off = ?, end_off = ?, orphaned = ? "
        "WHERE id = ?",
        (start_off, end_off, 1 if orphaned else 0, highlight_id),
    )


def delete_highlight(conn: sqlite3.Connection, highlight_id: int) -> int:
    return conn.execute(
        "DELETE FROM highlights WHERE id = ?", (highlight_id,)
    ).rowcount


def highlight_count(conn: sqlite3.Connection, path: str) -> int:
    row = conn.execute(
        "SELECT COUNT(*) AS total FROM highlights WHERE path = ?", (path,)
    ).fetchone()
    return int(row["total"] if row else 0)


# ------------------------------------------------------------ properties
def replace_properties(
    conn: sqlite3.Connection, path: str, values: list[tuple[str, str]]
) -> None:
    conn.execute("DELETE FROM properties WHERE path = ?", (path,))
    conn.executemany(
        "INSERT OR IGNORE INTO properties(path, name, value) VALUES (?, ?, ?)",
        [(path, name, value) for name, value in values],
    )


def properties_for(conn: sqlite3.Connection, path: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT name, value FROM properties WHERE path = ? ORDER BY name",
        (path,),
    ).fetchall()


def paths_with_property(
    conn: sqlite3.Connection, name: str, value: str
) -> set[str]:
    return {
        row["path"]
        for row in conn.execute(
            "SELECT path FROM properties WHERE name = ? AND value = ?",
            (name, value),
        )
    }


def note_list(
    conn: sqlite3.Connection,
    required: list[tuple[str, str]],
    sort: str = "path",
) -> list[sqlite3.Row]:
    """Files matching every (name, value) pair, ordered for the notes list."""
    clauses: list[str] = []
    params: list[object] = []
    for name, value in required:
        clauses.append(
            "EXISTS (SELECT 1 FROM properties p WHERE p.path = files.path "
            "AND p.name = ? AND p.value = ?)"
        )
        params.extend([name, value])

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    order = {
        "path": "path ASC",
        "-path": "path DESC",
        "modified": "mtime ASC",
        "-modified": "mtime DESC",
        "created": "COALESCE(created, '') ASC",
        "-created": "COALESCE(created, '') DESC",
    }.get(sort, "path ASC")

    return conn.execute(
        f"SELECT id, path, created, mtime FROM files {where} ORDER BY {order}",  # noqa: S608 - fixed fragments
        params,
    ).fetchall()

def all_properties(conn: sqlite3.Connection, name: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT path, value FROM properties WHERE name = ? ORDER BY path",
        (name,),
    ).fetchall()


def property_values(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT path, name, value FROM properties ORDER BY path, name, value"
    ).fetchall()


# ------------------------------------------------------------ model calls
def add_model_call(
    conn: sqlite3.Connection,
    ts: str,
    model: str,
    purpose: str,
    prompt_hash: str,
    prompt_tokens: int,
    completion_tokens: int,
    latency_ms: int,
) -> None:
    conn.execute(
        "INSERT INTO model_calls(ts, model, purpose, prompt_hash, "
        "prompt_tokens, completion_tokens, latency_ms) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            ts,
            model,
            purpose,
            prompt_hash,
            prompt_tokens,
            completion_tokens,
            latency_ms,
        ),
    )


def usage_by_day(conn: sqlite3.Connection, days: int = 30) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT substr(ts, 1, 10) AS day, purpose, model, "
        "COUNT(*) AS calls, SUM(prompt_tokens) AS prompt_tokens, "
        "SUM(completion_tokens) AS completion_tokens, "
        "SUM(latency_ms) AS latency_ms "
        "FROM model_calls WHERE ts >= date('now', ?) "
        "GROUP BY day, purpose, model ORDER BY day DESC",
        (f"-{max(days, 1)} days",),
    ).fetchall()


# ------------------------------------------------------------- reviews
def add_review(
    conn: sqlite3.Connection,
    highlight_id: int,
    due: str,
    interval: int,
    created: str,
) -> int:
    cursor = conn.execute(
        "INSERT INTO reviews(highlight_id, due, interval, created) "
        "VALUES (?, ?, ?, ?) "
        "ON CONFLICT(highlight_id) DO UPDATE SET due = excluded.due, "
        "interval = excluded.interval",
        (highlight_id, due, interval, created),
    )
    return int(cursor.lastrowid or 0)


def review_for(conn: sqlite3.Connection, highlight_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT r.*, h.path, h.quote, h.comment, h.orphaned "
        "FROM reviews r JOIN highlights h ON h.id = r.highlight_id "
        "WHERE r.highlight_id = ?",
        (highlight_id,),
    ).fetchone()


def due_reviews(
    conn: sqlite3.Connection, now: str, limit: int = 20
) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT r.id, r.highlight_id, r.due, r.interval, r.streak, "
        "h.path, h.quote, h.comment, h.orphaned "
        "FROM reviews r JOIN highlights h ON h.id = r.highlight_id "
        "WHERE r.due <= ? ORDER BY r.due ASC LIMIT ?",
        (now, limit),
    ).fetchall()


def update_review(
    conn: sqlite3.Connection,
    review_id: int,
    due: str,
    interval: int,
    streak: int,
    last_result: str,
) -> None:
    conn.execute(
        "UPDATE reviews SET due = ?, interval = ?, streak = ?, "
        "last_result = ? WHERE id = ?",
        (due, interval, streak, last_result, review_id),
    )


def review_by_id(conn: sqlite3.Connection, review_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT r.*, h.path, h.quote, h.comment "
        "FROM reviews r JOIN highlights h ON h.id = r.highlight_id "
        "WHERE r.id = ?",
        (review_id,),
    ).fetchone()


def digest_seen(conn: sqlite3.Connection, day: str, item: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM digest_seen WHERE day = ? AND item = ?", (day, item)
    ).fetchone()
    return row is not None


def mark_digest_seen(conn: sqlite3.Connection, day: str, item: str) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO digest_seen(day, item) VALUES (?, ?)", (day, item)
    )


def chunk_for_highlight(
    conn: sqlite3.Connection, highlight_id: int
) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT id FROM chunks WHERE highlight_id = ?", (highlight_id,)
    ).fetchone()


def delete_chunk(conn: sqlite3.Connection, chunk_id: int) -> None:
    conn.execute("DELETE FROM chunks_fts WHERE rowid = ?", (chunk_id,))
    conn.execute("DELETE FROM vectors WHERE chunk_id = ?", (chunk_id,))
    conn.execute("DELETE FROM chunks WHERE id = ?", (chunk_id,))

def orphan_highlights(conn: sqlite3.Connection, path: str) -> None:
    conn.execute(
        "UPDATE highlights SET orphaned = 1 WHERE path = ?", (path,)
    )


# Deprecated import aliases. The stored vocabulary is "highlight"; these names
# remain so existing Python callers keep working.
add_annotation = add_highlight
annotations_for = highlights_for
annotation = highlight
all_annotations = all_highlights
update_annotation_anchor = update_highlight_anchor
delete_annotation = delete_highlight
annotation_count = highlight_count
chunk_for_annotation = chunk_for_highlight
orphan_annotations = orphan_highlights


def set_saved_frequency(
    conn: sqlite3.Connection, name: str, frequency: str
) -> int:
    return conn.execute(
        "UPDATE saved_searches SET frequency = ? WHERE name = ?",
        (frequency, name),
    ).rowcount


def touch_research(conn: sqlite3.Connection, search_id: int, ts: str) -> None:
    conn.execute(
        "UPDATE saved_searches SET last_research = ? WHERE id = ?",
        (ts, search_id),
    )


def research_seen(conn: sqlite3.Connection, query: str) -> set[str]:
    return {
        row["path"]
        for row in conn.execute(
            "SELECT path FROM research_seen WHERE query = ?", (query,)
        )
    }


def mark_research_seen(
    conn: sqlite3.Connection, query: str, path: str, ts: str
) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO research_seen(query, path, seen) VALUES (?, ?, ?)",
        (query, path, ts),
    )

# ------------------------------------------------------------------ jobs
JOBS_KEEP = 20
UNDO_BATCHES_KEEP = 10


def create_job(
    conn: sqlite3.Connection, job_id: str, kind: str, created: str
) -> None:
    """Insert a running job and keep only the newest few."""
    conn.execute(
        "INSERT INTO jobs(id, kind, status, counters, error, created, updated) "
        "VALUES (?, ?, 'running', NULL, NULL, ?, ?)",
        (job_id, kind, created, created),
    )
    conn.execute(
        "DELETE FROM jobs WHERE id NOT IN "
        "(SELECT id FROM jobs ORDER BY rowid DESC LIMIT ?)",
        (JOBS_KEEP,),
    )


def update_job(
    conn: sqlite3.Connection,
    job_id: str,
    updated: str,
    status: str | None = None,
    counters: dict | None = None,
    error: str | None = None,
) -> None:
    conn.execute(
        "UPDATE jobs SET status = COALESCE(?, status), "
        "counters = COALESCE(?, counters), error = ?, updated = ? WHERE id = ?",
        (
            status,
            json.dumps(counters) if counters is not None else None,
            error,
            updated,
            job_id,
        ),
    )


def get_job(conn: sqlite3.Connection, job_id: str) -> dict | None:
    row = conn.execute(
        "SELECT id, kind, status, counters, error, created, updated "
        "FROM jobs WHERE id = ?",
        (job_id,),
    ).fetchone()
    if row is None:
        return None

    data: dict = {
        "id": row["id"],
        "kind": row["kind"],
        "status": row["status"],
        "counters": json.loads(row["counters"]) if row["counters"] else None,
        "error": row["error"],
        "created": row["created"],
        "updated": row["updated"],
        # Older clients read these names; they are aliases, not extra state.
        "started": row["created"],
    }
    if row["status"] != "running":
        data["finished"] = row["updated"]
    return data


# ------------------------------------------------------------------ undo
def add_undo_batch(
    conn: sqlite3.Connection,
    token: str,
    entries: Sequence[dict],
    created: str,
) -> None:
    """Store an undo snapshot and keep only the newest ten batches."""
    conn.execute(
        "INSERT INTO undo_batches(token, created) VALUES (?, ?)", (token, created)
    )
    conn.executemany(
        "INSERT INTO undo_items(token, ord, path, content, moved_to, trashed) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        [
            (
                token,
                order,
                entry["path"],
                entry["content"],
                entry.get("moved_to"),
                entry.get("trashed"),
            )
            for order, entry in enumerate(entries)
        ],
    )
    conn.execute(
        "DELETE FROM undo_batches WHERE token NOT IN "
        "(SELECT token FROM undo_batches ORDER BY rowid DESC LIMIT ?)",
        (UNDO_BATCHES_KEEP,),
    )


def take_undo_batch(
    conn: sqlite3.Connection, token: str
) -> list[dict] | None:
    """Claim a batch for a single undo. Returns None when already used."""
    row = conn.execute(
        "SELECT 1 FROM undo_batches WHERE token = ?", (token,)
    ).fetchone()
    if row is None:
        return None

    entries = [
        {
            "path": item["path"],
            "content": item["content"],
            "moved_to": item["moved_to"],
            "trashed": item["trashed"],
        }
        for item in conn.execute(
            "SELECT path, content, moved_to, trashed FROM undo_items "
            "WHERE token = ? ORDER BY ord",
            (token,),
        )
    ]
    conn.execute("DELETE FROM undo_batches WHERE token = ?", (token,))
    return entries
