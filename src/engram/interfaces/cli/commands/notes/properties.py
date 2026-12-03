"""Typed properties and the filtered note list."""

from __future__ import annotations

from ..... import api, config
from ... import runtime


def _cmd_properties(args) -> int:
    cfg = config.load()
    items = api.property_schema(cfg)
    if not items:
        print("no typed properties yet; define them in Settings or .engram/properties.json")
        return 0

    for item in items:
        scope = item["scope"] or "global"
        options = ", ".join(item["options"]) or "-"
        print(f"{item['name']:<14} {item['type']:<12} {scope:<12} {options}")
    return 0


def _cmd_notes(args) -> int:
    cfg = config.load()
    conn = runtime._connect(cfg)
    try:
        result = api.note_list(
            conn, cfg, api.parse_property_filters(args.where or ""), args.sort
        )
    finally:
        conn.close()

    for note in result["notes"]:
        values = "  ".join(
            f"{name}={value}" for name, value in sorted(note["values"].items())
        )
        print(f"{note['path']:<40} {values}")
    return 0
