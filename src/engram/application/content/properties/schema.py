"""Typed property schema, validation and migration."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from ....config import Settings
from ....core.errors import EngramError
from ....core.text.properties import PROPERTY_TYPES, RESERVED_META, coerce_property
from ....parse import frontmatter
from ....store import sqlite
from ....store.sqlite import notes as note_store
from ...content.notes.paths import resolve_note
from ...content.notes.write import write_note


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
        values = note_store.all_properties(conn, prop["name"])
    finally:
        conn.close()

    changed = 0
    failed: list[str] = []
    for rel in sorted({row["path"] for row in values}):
        target = resolve_note(cfg, rel)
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
        write_note(cfg, rel, f"---\n{front}\n---\n{body}")
        changed += 1

    return {
        "name": prop["name"],
        "from": old_kind,
        "to": prop["type"],
        "changed": changed,
        "failed": failed[:10],
    }
