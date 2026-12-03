"""Logged queries, events and note views."""

from __future__ import annotations

import sqlite3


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
