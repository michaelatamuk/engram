"""Public note links."""

from __future__ import annotations

import sqlite3


def list_all(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, path, created FROM share_links ORDER BY created DESC"
    ).fetchall()


def for_path(conn: sqlite3.Connection, path: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT id, path, created FROM share_links WHERE path = ?", (path,)
    ).fetchone()


def get(conn: sqlite3.Connection, share_id: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT id, path, created FROM share_links WHERE id = ?", (share_id,)
    ).fetchone()


def replace(conn: sqlite3.Connection, share_id: str, path: str, created: str) -> None:
    conn.execute("DELETE FROM share_links WHERE path = ?", (path,))
    conn.execute(
        "INSERT INTO share_links(id, path, created) VALUES (?, ?, ?)",
        (share_id, path, created),
    )


def remove(conn: sqlite3.Connection, share_id: str) -> bool:
    cursor = conn.execute("DELETE FROM share_links WHERE id = ?", (share_id,))
    return cursor.rowcount > 0
