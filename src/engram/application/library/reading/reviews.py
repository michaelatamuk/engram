"""Spaced reviews for highlights."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from ....config import Settings
from ....core.errors import EngramError
from ....store import sqlite
from ...clock import now as clock_now

REVIEW_INTERVALS = (1, 3, 7, 21, 60)


def add_review(cfg: Settings, highlight_id: int) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        if sqlite.highlight(conn, highlight_id) is None:
            raise EngramError(f"no highlight {highlight_id}")
        due = (datetime.now(UTC) + timedelta(days=1)).isoformat(
            timespec="seconds"
        )
        sqlite.add_review(conn, highlight_id, due, 1, clock_now())
        conn.commit()
    finally:
        conn.close()
    return {
        "highlight_id": highlight_id,
        # Deprecated response alias for clients released against v0.1.1.
        "annotation_id": highlight_id,
        "due": due,
        "interval": 1,
    }


def due_reviews(conn, now: str | None = None, limit: int = 20) -> list[dict]:
    rows = sqlite.due_reviews(conn, now or clock_now(), min(max(limit, 1), 100))
    return [
        {
            "id": row["id"],
            "highlight_id": row["highlight_id"],
            # Deprecated response alias for clients released against v0.1.1.
            "annotation_id": row["highlight_id"],
            "path": row["path"],
            "quote": row["quote"],
            "comment": row["comment"],
            "due": row["due"],
            "interval": row["interval"],
            "streak": row["streak"],
            "orphaned": bool(row["orphaned"]),
        }
        for row in rows
    ]


def answer_review(cfg: Settings, review_id: int, result: str) -> dict:
    if result not in {"remembered", "forgot", "later"}:
        raise EngramError("result must be remembered, forgot or later")
    conn = sqlite.connect(cfg.db_path)
    try:
        row = sqlite.review_by_id(conn, review_id)
        if row is None:
            raise EngramError(f"no review {review_id}")

        interval = int(row["interval"])
        streak = int(row["streak"])
        if result == "remembered":
            later = [value for value in REVIEW_INTERVALS if value > interval]
            interval = later[0] if later else REVIEW_INTERVALS[-1]
            streak += 1
        elif result == "forgot":
            interval = 1
            streak = 0
        due = (datetime.now(UTC) + timedelta(days=interval)).isoformat(
            timespec="seconds"
        )
        sqlite.update_review(conn, review_id, due, interval, streak, result)
        conn.commit()
    finally:
        conn.close()
    return {"id": review_id, "due": due, "interval": interval, "result": result}
