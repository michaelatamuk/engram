"""Record that a note was viewed, for resurfacing and salience."""

from __future__ import annotations

from ...store import sqlite
from ..clock import now


def note_viewed(conn, path: str) -> None:
    sqlite.record_view(conn, path, now())
    conn.commit()
