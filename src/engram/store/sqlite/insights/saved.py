"""Saved searches and their research schedule."""

from __future__ import annotations

import sqlite3


def add_saved_search(
    conn: sqlite3.Connection, name: str, query: str, created: str
) -> None:
    conn.execute(
        "INSERT INTO saved_searches(name, query, created) VALUES (?, ?, ?) "
        "ON CONFLICT(name) DO UPDATE SET query = excluded.query",
        (name, query, created),
    )


def saved_searches(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, name, query, created, last_run, frequency, last_research "
        "FROM saved_searches ORDER BY name"
    ).fetchall()


def remove_saved_search(conn: sqlite3.Connection, name: str) -> int:
    return conn.execute("DELETE FROM saved_searches WHERE name = ?", (name,)).rowcount


def touch_saved_search(conn: sqlite3.Connection, search_id: int, ts: str) -> None:
    conn.execute(
        "UPDATE saved_searches SET last_run = ? WHERE id = ?", (ts, search_id)
    )


def set_saved_frequency(
    conn: sqlite3.Connection, name: str, frequency: str
) -> int:
    return conn.execute(
        "UPDATE saved_searches SET frequency = ? WHERE name = ?",
        (frequency, name),
    ).rowcount


def touch_research(conn: sqlite3.Connection, search_id: int, ts: str) -> None:
    conn.execute(
        "UPDATE saved_searches SET last_research = ? WHERE id = ?",
        (ts, search_id),
    )


def research_seen(conn: sqlite3.Connection, query: str) -> set[str]:
    return {
        row["path"]
        for row in conn.execute(
            "SELECT path FROM research_seen WHERE query = ?", (query,)
        )
    }


def mark_research_seen(
    conn: sqlite3.Connection, query: str, path: str, ts: str
) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO research_seen(query, path, seen) VALUES (?, ?, ?)",
        (query, path, ts),
    )
