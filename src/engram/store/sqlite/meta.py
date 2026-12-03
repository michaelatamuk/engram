"""SQLite access by table/domain."""

from __future__ import annotations

import sqlite3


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
