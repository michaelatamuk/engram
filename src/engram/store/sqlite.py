"""SQLite storage: connection, schema, and the statements we need."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from pathlib import Path

_SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(_SCHEMA_PATH.read_text(encoding="utf-8"))
    return conn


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
    for table in ("vectors", "chunks_fts", "chunks", "files", "meta"):
        conn.execute(f"DELETE FROM {table}")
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
    conn: sqlite3.Connection, path: str, mtime: float, sha: str
) -> tuple[int, bool]:
    """Insert or update a file row. Returns ``(id, created)``."""
    row = find_file(conn, path)
    if row:
        conn.execute(
            "UPDATE files SET mtime = ?, sha = ? WHERE id = ?", (mtime, sha, row["id"])
        )
        return int(row["id"]), False

    cursor = conn.execute(
        "INSERT INTO files(path, mtime, sha) VALUES (?, ?, ?)", (path, mtime, sha)
    )
    if cursor.lastrowid is None:
        raise RuntimeError("sqlite did not return a row id for the new file")
    return int(cursor.lastrowid), True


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
    conn: sqlite3.Connection, file_id: int, order: int, heading: str, text: str
) -> int:
    cursor = conn.execute(
        "INSERT INTO chunks(file_id, ord, heading, text) VALUES (?, ?, ?, ?)",
        (file_id, order, heading, text),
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
        SELECT c.id, c.heading, c.text, f.path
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
) -> tuple[tuple[int, int], list[tuple[int, bytes]]]:
    """Every stored vector plus a cheap stamp for cache invalidation."""
    count, top = conn.execute(
        "SELECT COUNT(*), COALESCE(MAX(chunk_id), 0) FROM vectors"
    ).fetchone()
    rows = conn.execute("SELECT chunk_id, data FROM vectors ORDER BY chunk_id").fetchall()
    return (count, top), [(row[0], row[1]) for row in rows]
