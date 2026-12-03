"""SQLite access by table/domain."""

from __future__ import annotations

import sqlite3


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


def orphan_highlights(conn: sqlite3.Connection, path: str) -> None:
    conn.execute(
        "UPDATE highlights SET orphaned = 1 WHERE path = ?", (path,)
    )
