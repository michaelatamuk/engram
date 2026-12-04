"""Imported email message ids."""

from __future__ import annotations

import sqlite3


def seen(conn: sqlite3.Connection, message_id: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM email_seen WHERE message_id = ?", (message_id,)
    ).fetchone()
    return row is not None


def mark(
    conn: sqlite3.Connection,
    message_id: str,
    path: str,
    subject: str,
    received: str,
) -> None:
    conn.execute(
        "INSERT INTO email_seen(message_id, path, subject, received) "
        "VALUES (?, ?, ?, ?) ON CONFLICT(message_id) DO UPDATE SET "
        "path = excluded.path, subject = excluded.subject, "
        "received = excluded.received",
        (message_id, path, subject, received),
    )


def count(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT COUNT(*) FROM email_seen").fetchone()
    return int(row[0]) if row else 0
