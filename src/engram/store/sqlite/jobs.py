"""Background jobs and bulk-undo state."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence

JOBS_KEEP = 20


UNDO_BATCHES_KEEP = 10


def create_job(
    conn: sqlite3.Connection, job_id: str, kind: str, created: str
) -> None:
    """Insert a running job and keep only the newest few."""
    conn.execute(
        "INSERT INTO jobs(id, kind, status, counters, error, created, updated) "
        "VALUES (?, ?, 'running', NULL, NULL, ?, ?)",
        (job_id, kind, created, created),
    )
    conn.execute(
        "DELETE FROM jobs WHERE id NOT IN "
        "(SELECT id FROM jobs ORDER BY rowid DESC LIMIT ?)",
        (JOBS_KEEP,),
    )


def update_job(
    conn: sqlite3.Connection,
    job_id: str,
    updated: str,
    status: str | None = None,
    counters: dict | None = None,
    error: str | None = None,
) -> None:
    conn.execute(
        "UPDATE jobs SET status = COALESCE(?, status), "
        "counters = COALESCE(?, counters), error = ?, updated = ? WHERE id = ?",
        (
            status,
            json.dumps(counters) if counters is not None else None,
            error,
            updated,
            job_id,
        ),
    )


def get_job(conn: sqlite3.Connection, job_id: str) -> dict | None:
    row = conn.execute(
        "SELECT id, kind, status, counters, error, created, updated "
        "FROM jobs WHERE id = ?",
        (job_id,),
    ).fetchone()
    if row is None:
        return None

    data: dict = {
        "id": row["id"],
        "kind": row["kind"],
        "status": row["status"],
        "counters": json.loads(row["counters"]) if row["counters"] else None,
        "error": row["error"],
        "created": row["created"],
        "updated": row["updated"],
        # Older clients read these names; they are aliases, not extra state.
        "started": row["created"],
    }
    if row["status"] != "running":
        data["finished"] = row["updated"]
    return data


def add_undo_batch(
    conn: sqlite3.Connection,
    token: str,
    entries: Sequence[dict],
    created: str,
) -> None:
    """Store an undo snapshot and keep only the newest ten batches."""
    conn.execute(
        "INSERT INTO undo_batches(token, created) VALUES (?, ?)", (token, created)
    )
    conn.executemany(
        "INSERT INTO undo_items(token, ord, path, content, moved_to, trashed) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        [
            (
                token,
                order,
                entry["path"],
                entry["content"],
                entry.get("moved_to"),
                entry.get("trashed"),
            )
            for order, entry in enumerate(entries)
        ],
    )
    conn.execute(
        "DELETE FROM undo_batches WHERE token NOT IN "
        "(SELECT token FROM undo_batches ORDER BY rowid DESC LIMIT ?)",
        (UNDO_BATCHES_KEEP,),
    )


def take_undo_batch(
    conn: sqlite3.Connection, token: str
) -> list[dict] | None:
    """Claim a batch for a single undo. Returns None when already used."""
    row = conn.execute(
        "SELECT 1 FROM undo_batches WHERE token = ?", (token,)
    ).fetchone()
    if row is None:
        return None

    entries = [
        {
            "path": item["path"],
            "content": item["content"],
            "moved_to": item["moved_to"],
            "trashed": item["trashed"],
        }
        for item in conn.execute(
            "SELECT path, content, moved_to, trashed FROM undo_items "
            "WHERE token = ? ORDER BY ord",
            (token,),
        )
    ]
    conn.execute("DELETE FROM undo_batches WHERE token = ?", (token,))
    return entries
