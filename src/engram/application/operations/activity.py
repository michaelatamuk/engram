"""Record that a note was viewed, for resurfacing and salience."""

from __future__ import annotations

from ...store.sqlite.insights import queries as query_store
from ..clock import now


def note_viewed(conn, path: str) -> None:
    query_store.record_view(conn, path, now())
    conn.commit()
