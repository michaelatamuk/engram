"""SQLite access by table/domain."""

from __future__ import annotations

import sqlite3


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
