"""The note list with its typed property values."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ....config import Settings
from ....store.sqlite import notes as note_store
from .schema import property_schema


def note_list(
    conn,
    cfg: Settings,
    filters: dict[str, str] | None = None,
    sort: str = "path",
) -> dict:
    """Every note with its typed values, filtered and sorted by properties."""
    required = sorted((filters or {}).items())
    rows = note_store.note_list(conn, required, sort)

    values: dict[str, dict[str, Any]] = {}
    for row in note_store.property_values(conn):
        bucket = values.setdefault(row["path"], {})
        current = bucket.get(row["name"])
        if current is None:
            bucket[row["name"]] = row["value"]
        elif isinstance(current, list):
            current.append(row["value"])
        else:
            bucket[row["name"]] = [current, row["value"]]

    return {
        "notes": [
            {
                "path": row["path"],
                "created": row["created"] or "",
                "modified": datetime.fromtimestamp(
                    row["mtime"], UTC
                ).isoformat(timespec="seconds"),
                "values": values.get(row["path"], {}),
            }
            for row in rows
        ],
        "schema": property_schema(cfg),
    }
