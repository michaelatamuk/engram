"""Durable tombstones for forgotten personal facts."""

from __future__ import annotations

import sqlite3


def add(
    conn: sqlite3.Connection,
    key: str,
    path: str,
    reason: str,
    created: str,
) -> None:
    conn.execute(
        "INSERT INTO memory_tombstones(key, path, reason, created) "
        "VALUES (?, ?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET path = excluded.path, "
        "reason = excluded.reason, created = excluded.created",
        (key, path, reason, created),
    )


def get(conn: sqlite3.Connection, key: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM memory_tombstones WHERE key = ?", (key,)
    ).fetchone()


def remove(conn: sqlite3.Connection, key: str) -> None:
    conn.execute("DELETE FROM memory_tombstones WHERE key = ?", (key,))


def all(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM memory_tombstones ORDER BY id DESC"
    ).fetchall()
