"""SQLite access by table/domain."""

from __future__ import annotations

import sqlite3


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
