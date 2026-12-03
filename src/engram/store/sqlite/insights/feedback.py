"""Answer feedback and its useful questions."""

from __future__ import annotations

import sqlite3


def add_feedback(
    conn: sqlite3.Connection,
    ts: str,
    question: str,
    useful: bool,
    sources: str,
) -> None:
    conn.execute(
        "INSERT INTO feedback(ts, question, useful, sources) VALUES (?, ?, ?, ?)",
        (ts, question, 1 if useful else 0, sources),
    )


def useful_questions(conn: sqlite3.Connection, limit: int = 200) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT question, sources FROM feedback WHERE useful = 1 "
        "ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()
