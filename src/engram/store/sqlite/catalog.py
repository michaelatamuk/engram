"""SQLite access by table/domain."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence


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
