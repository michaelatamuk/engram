"""Typed front-matter properties: schema, migration, lookup and listing.

The schema lives in ``.engram/properties.json`` inside the vault. Every write
goes through :func:`engram.application.notes.write_note`, so a property edit
also refreshes the index.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from ..config import Settings
from ..core.errors import EngramError
from ..core.text.properties import PROPERTY_TYPES, RESERVED_META, coerce_property
from ..parse import frontmatter
from ..store import sqlite
from . import notes


def schema_path(cfg: Settings) -> Path:
    return cfg.vault / ".engram" / "properties.json"


def property_schema(cfg: Settings) -> list[dict]:
    path = schema_path(cfg)
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    items = data.get("properties") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return []

    clean: list[dict] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        kind = str(item.get("type") or "text")
        if not name or kind not in PROPERTY_TYPES:
            continue
        clean.append(
            {
                "name": name,
                "type": kind,
                "scope": str(item.get("scope") or "").strip().strip("/"),
                "options": [str(option) for option in item.get("options") or []],
            }
        )
    return clean


def save_property_schema(cfg: Settings, items: list[dict]) -> dict:
    """Validate the schema, migrate changed types, then store it."""
    old = {item["name"]: item for item in property_schema(cfg)}
    clean: list[dict] = []
    seen: set[str] = set()
    for item in items:
        name = str(item.get("name") or "").strip()
        kind = str(item.get("type") or "text")
        if not name:
            raise EngramError("a property needs a name")
        if name.lower() in RESERVED_META:
            raise EngramError(f"{name!r} is reserved")
        if kind not in PROPERTY_TYPES:
            raise EngramError(f"unknown property type: {kind}")
        if name in seen:
            raise EngramError(f"duplicate property: {name}")
        seen.add(name)
        clean.append(
            {
                "name": name,
                "type": kind,
                "scope": str(item.get("scope") or "").strip().strip("/"),
                "options": [
                    str(option).strip()
                    for option in item.get("options") or []
                    if str(option).strip()
                ],
            }
        )

    report: list[dict] = []
    for prop in clean:
        before = old.get(prop["name"])
        if before and before["type"] != prop["type"]:
            report.append(_migrate_property(cfg, prop, before["type"]))

    path = schema_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"properties": clean}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return {"properties": clean, "migration": report}


def _migrate_property(cfg: Settings, prop: dict, old_kind: str) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        values = sqlite.all_properties(conn, prop["name"])
    finally:
        conn.close()

    changed = 0
    failed: list[str] = []
    for rel in sorted({row["path"] for row in values}):
        target = notes.resolve_note(cfg, rel)
        if not target.is_file():
            continue
        meta, body = frontmatter.split(
            target.read_text(encoding="utf-8", errors="replace")
        )
        try:
            converted = coerce_property(
                meta.get(prop["name"]), prop["type"], prop["options"]
            )
        except EngramError:
            failed.append(rel)
            continue
        if converted is None:
            meta.pop(prop["name"], None)
        else:
            meta[prop["name"]] = converted
        front = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False).rstrip()
        notes.write_note(cfg, rel, f"---\n{front}\n---\n{body}")
        changed += 1

    return {
        "name": prop["name"],
        "from": old_kind,
        "to": prop["type"],
        "changed": changed,
        "failed": failed[:10],
    }


def properties_of(conn, cfg: Settings, rel: str) -> dict:
    """Schema definitions that apply to this note plus the note's values."""
    specs = [
        item
        for item in property_schema(cfg)
        if not item["scope"] or rel.startswith(item["scope"] + "/")
    ]
    values: dict[str, list[str]] = {}
    for row in sqlite.properties_for(conn, rel):
        values.setdefault(row["name"], []).append(row["value"])

    return {
        "schema": specs,
        "values": {
            name: value if len(value) > 1 else value[0]
            for name, value in values.items()
        },
    }


def note_list(
    conn,
    cfg: Settings,
    filters: dict[str, str] | None = None,
    sort: str = "path",
) -> dict:
    """Every note with its typed values, filtered and sorted by properties."""
    required = sorted((filters or {}).items())
    rows = sqlite.note_list(conn, required, sort)

    values: dict[str, dict[str, Any]] = {}
    for row in sqlite.property_values(conn):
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


def parse_property_filters(raw: str) -> dict[str, str]:
    """`status=active priority=high` -> dict. Unknown tokens are ignored."""
    filters: dict[str, str] = {}
    for token in raw.split():
        name, separator, value = token.partition("=")
        if separator and name.strip() and value.strip():
            filters[name.strip()] = value.strip()
    return filters
