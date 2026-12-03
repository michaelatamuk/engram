"""SQLite access by table/domain."""

from __future__ import annotations

import sqlite3


def add_proposal(
    conn: sqlite3.Connection,
    signature: str,
    kind: str,
    payload: str,
    evidence: str,
    model: str,
    created: str,
) -> bool:
    """Insert unless this exact proposal was seen before, accepted or rejected."""
    cursor = conn.execute(
        "INSERT OR IGNORE INTO proposals(signature, kind, payload, evidence, model, created) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (signature, kind, payload, evidence, model, created),
    )
    return cursor.rowcount > 0


def pending_proposals(conn: sqlite3.Connection, limit: int = 50) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM proposals WHERE status = 'pending' ORDER BY id LIMIT ?",
        (limit,),
    ).fetchall()


def proposal(conn: sqlite3.Connection, proposal_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM proposals WHERE id = ?", (proposal_id,)
    ).fetchone()


def set_proposal_status(
    conn: sqlite3.Connection, proposal_id: int, status: str
) -> None:
    conn.execute(
        "UPDATE proposals SET status = ? WHERE id = ?", (status, proposal_id)
    )
