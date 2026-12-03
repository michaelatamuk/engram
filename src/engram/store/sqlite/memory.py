"""SQLite access by table/domain."""

from __future__ import annotations

import sqlite3


def add_event(
    conn: sqlite3.Connection, ts: str, kind: str, ref: str, payload: str = "{}"
) -> None:
    conn.execute(
        "INSERT INTO events(ts, kind, ref, payload) VALUES (?, ?, ?, ?)",
        (ts, kind, ref, payload),
    )


def recent_events(conn: sqlite3.Connection, limit: int = 20) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT ts, kind, ref FROM events ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()


def upsert_entity(
    conn: sqlite3.Connection, name: str, display: str, kind: str = "term"
) -> int:
    row = conn.execute("SELECT id FROM entities WHERE name = ?", (name,)).fetchone()
    if row is not None:
        return int(row["id"])

    cursor = conn.execute(
        "INSERT INTO entities(name, display, kind) VALUES (?, ?, ?)",
        (name, display, kind),
    )
    if cursor.lastrowid is None:
        raise RuntimeError("sqlite did not return a row id for the new entity")
    return int(cursor.lastrowid)


def clear_memory(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM mentions")
    conn.execute("DELETE FROM entities")


def replace_mentions(
    conn: sqlite3.Connection, path: str, entries: list[tuple[int, str, str | None]]
) -> None:
    conn.execute("DELETE FROM mentions WHERE path = ?", (path,))
    for entity_id, snippet, created in entries:
        conn.execute(
            "INSERT OR IGNORE INTO mentions(entity_id, path, snippet, created) "
            "VALUES (?, ?, ?, ?)",
            (entity_id, path, snippet, created),
        )


def entity_row(conn: sqlite3.Connection, name: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM entities WHERE name = ?", (name,)).fetchone()


def entity_mentions(conn: sqlite3.Connection, name: str) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT m.path, m.snippet, m.created
        FROM mentions m
        JOIN entities e ON e.id = m.entity_id
        WHERE e.name = ?
        ORDER BY COALESCE(m.created, ''), m.path
        """,
        (name,),
    ).fetchall()


def all_entities(conn: sqlite3.Connection, limit: int = 50) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT name, display, kind, salience, pinned FROM entities "
        "ORDER BY salience DESC, display ASC LIMIT ?",
        (limit,),
    ).fetchall()


def set_salience(conn: sqlite3.Connection, entity_id: int, value: float) -> None:
    conn.execute("UPDATE entities SET salience = ? WHERE id = ?", (value, entity_id))


def entity_pinned(conn: sqlite3.Connection, entity_id: int) -> bool:
    row = conn.execute(
        "SELECT pinned FROM entities WHERE id = ?", (entity_id,)
    ).fetchone()
    return bool(row["pinned"]) if row else False


def set_pinned(conn: sqlite3.Connection, name: str, pinned: bool) -> None:
    conn.execute(
        "UPDATE entities SET pinned = ? WHERE name = ?", (1 if pinned else 0, name)
    )


def path_salience(conn: sqlite3.Connection) -> dict[str, float]:
    rows = conn.execute(
        "SELECT m.path, MAX(e.salience) AS value FROM mentions m "
        "JOIN entities e ON e.id = m.entity_id GROUP BY m.path"
    ).fetchall()
    return {row["path"]: float(row["value"]) for row in rows}
