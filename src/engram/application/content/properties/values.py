"""Read a note's typed values and parse property filters."""

from __future__ import annotations

from ....config import Settings
from ....store.sqlite import notes as note_store
from .schema import property_schema


def properties_of(conn, cfg: Settings, rel: str) -> dict:
    """Schema definitions that apply to this note plus the note's values."""
    specs = [
        item
        for item in property_schema(cfg)
        if not item["scope"] or rel.startswith(item["scope"] + "/")
    ]
    values: dict[str, list[str]] = {}
    for row in note_store.properties_for(conn, rel):
        values.setdefault(row["name"], []).append(row["value"])

    return {
        "schema": specs,
        "values": {
            name: value if len(value) > 1 else value[0]
            for name, value in values.items()
        },
    }


def parse_property_filters(raw: str) -> dict[str, str]:
    """`status=active priority=high` -> dict. Unknown tokens are ignored."""
    filters: dict[str, str] = {}
    for token in raw.split():
        name, separator, value = token.partition("=")
        if separator and name.strip() and value.strip():
            filters[name.strip()] = value.strip()
    return filters
