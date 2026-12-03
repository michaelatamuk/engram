"""Note lifecycle: resolve, write, delete, restore, rename, tags and bulk edits.

``write_note`` is the single write path. Everything that changes a note goes
through it so the index, revisions and sha preconditions stay consistent.
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from ..config import Settings
from ..core.errors import Conflict, EngramError
from ..parse import frontmatter
from ..store import sqlite
from .clock import now
from .index import INGEST_LOCK, index_file, ingest


def resolve_note(cfg: Settings, rel: str) -> Path:
    root = cfg.vault.resolve()
    target = (cfg.vault / rel).resolve()
    if target != root and root not in target.parents:
        raise EngramError(f"path is outside the vault: {rel}")
    return target


def write_note(
    cfg: Settings,
    rel: str,
    content: str,
    expected_sha: str | None = None,
) -> dict:
    """The single write path: atomic write, revision, reindex, sha precondition."""
    target = resolve_note(cfg, rel)

    if expected_sha is not None:
        if not target.is_file():
            raise Conflict(f"{rel} no longer exists")
        current = hashlib.sha256(target.read_bytes()).hexdigest()
        if current != expected_sha:
            raise Conflict(f"{rel} changed since it was read")

    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(target)

    sha = hashlib.sha256(target.read_bytes()).hexdigest()
    conn = sqlite.connect(cfg.db_path)
    try:
        counters = {
            "new": 0,
            "updated": 0,
            "unchanged": 0,
            "emptied": 0,
            "removed": 0,
            "renamed": 0,
            "chunks": 0,
        }
        with INGEST_LOCK:
            index_file(conn, cfg, target, cfg.vault, counters, {}, full=True)
            conn.commit()
    finally:
        conn.close()
    return {"path": rel, "sha": sha}


def delete_note(cfg: Settings, rel: str) -> dict:
    target = resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"not found: {rel}")

    trash = cfg.vault / ".engram-trash"
    trash.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
    name = f"{stamp}__{rel.replace('/', '__')}"
    target.replace(trash / name)

    conn = sqlite.connect(cfg.db_path)
    try:
        ingest(conn, cfg)
    finally:
        conn.close()
    return {"trashed": name}


def trashed(cfg: Settings) -> list[str]:
    trash = cfg.vault / ".engram-trash"
    if not trash.is_dir():
        return []
    return sorted(path.name for path in trash.glob("*"))


def undelete(cfg: Settings, name: str) -> dict:
    trash = cfg.vault / ".engram-trash"
    matches = sorted(trash.glob(f"*{name}*")) if trash.is_dir() else []
    if not matches:
        raise EngramError(f"nothing in the trash matches {name!r}")

    source = matches[0]
    _, _, encoded = source.name.partition("__")
    rel = encoded.replace("__", "/")

    target = resolve_note(cfg, rel)
    target.parent.mkdir(parents=True, exist_ok=True)
    source.replace(target)

    conn = sqlite.connect(cfg.db_path)
    try:
        ingest(conn, cfg)
    finally:
        conn.close()
    return {"path": rel}


def history(cfg: Settings, rel: str) -> list[dict]:
    conn = sqlite.connect(cfg.db_path)
    try:
        return [
            {"sha": row["sha"], "created": row["created"]}
            for row in sqlite.revisions(conn, rel)
        ]
    finally:
        conn.close()


def restore_revision(cfg: Settings, rel: str, sha: str) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        content = sqlite.revision_content(conn, rel, sha)
    finally:
        conn.close()

    if content is None:
        raise EngramError(f"no revision {sha!r} for {rel}")
    return write_note(cfg, rel, content)


def rename_note(cfg: Settings, old: str, new: str) -> dict:
    """Move a note and reindex. Rename detection rewrites inbound links."""
    source = resolve_note(cfg, old)
    if not source.is_file():
        raise EngramError(f"not found: {old}")

    target = resolve_note(cfg, new)
    if target.exists():
        raise EngramError(f"target already exists: {new}")

    target.parent.mkdir(parents=True, exist_ok=True)
    source.replace(target)

    conn = sqlite.connect(cfg.db_path)
    try:
        ingest(conn, cfg)
    finally:
        conn.close()
    return {"path": new}


def tags(conn) -> list[dict]:
    rows = conn.execute(
        "SELECT tag, COUNT(*) AS total FROM tags "
        "GROUP BY tag ORDER BY total DESC, tag ASC"
    ).fetchall()
    return [{"tag": row["tag"], "count": row["total"]} for row in rows]


def set_tags(cfg: Settings, rel: str, new_tags: list[str]) -> dict:
    """Rewrite the note's front matter tags through the write path."""
    target = resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"not found: {rel}")

    meta, body = frontmatter.split(
        target.read_text(encoding="utf-8", errors="replace")
    )
    meta["tags"] = sorted({tag.strip().lower() for tag in new_tags if tag.strip()})

    front = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False).rstrip()
    content = f"---\n{front}\n---\n{body}"
    return write_note(cfg, rel, content)


def set_property(cfg: Settings, rel: str, name: str, value: Any) -> dict:
    """Write one typed value into front matter through the single write path."""
    from .properties import coerce_property, property_schema

    specs = {item["name"]: item for item in property_schema(cfg)}
    spec = specs.get(name, {"type": "text", "options": []})

    target = resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"not found: {rel}")

    meta, body = frontmatter.split(
        target.read_text(encoding="utf-8", errors="replace")
    )
    converted = coerce_property(
        value, spec["type"], spec.get("options") or []
    )
    if converted is None:
        meta.pop(name, None)
    else:
        meta[name] = converted

    front = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False).rstrip()
    write_note(cfg, rel, f"---\n{front}\n---\n{body}")
    return {"path": rel, "name": name, "value": converted}


def _remember_undo(cfg: Settings, entries: list[dict]) -> str:
    token = uuid.uuid4().hex[:12]
    conn = sqlite.connect(cfg.db_path)
    try:
        with sqlite.writing(conn):
            sqlite.add_undo_batch(conn, token, entries, now())
    finally:
        conn.close()
    return token


def bulk_notes(
    cfg: Settings, action: str, paths: list[str], value: str = ""
) -> dict:
    """Tag, move or trash many notes, keeping an exact snapshot for undo."""
    if action not in {"tag", "move", "delete"}:
        raise EngramError(f"unknown bulk action: {action}")
    if not paths:
        raise EngramError("nothing selected")

    entries: list[dict] = []
    for rel in paths[:50]:
        target = resolve_note(cfg, rel)
        if not target.is_file():
            continue

        content = target.read_text(encoding="utf-8", errors="replace")
        entry: dict = {"path": rel, "content": content}
        touched = False

        if action == "tag":
            tag = value.strip().lower()
            if not tag:
                raise EngramError("a tag is required")
            meta, _ = frontmatter.split(content)
            existing = list(frontmatter.tags_of(meta))
            if tag not in existing:
                set_tags(cfg, rel, [*existing, tag])
                touched = True

        elif action == "move":
            folder = value.strip().strip("/")
            destination = (
                f"{folder}/{Path(rel).name}" if folder else Path(rel).name
            )
            if destination != rel:
                dest_target = resolve_note(cfg, destination)
                if dest_target.exists():
                    raise Conflict(f"already exists: {destination}")
                dest_target.parent.mkdir(parents=True, exist_ok=True)
                target.replace(dest_target)
                entry["moved_to"] = destination
                touched = True

        else:
            result = delete_note(cfg, rel)
            entry["trashed"] = result["trashed"]
            touched = True

        if touched:
            entries.append(entry)

    if action == "move" and entries:
        conn = sqlite.connect(cfg.db_path)
        try:
            ingest(conn, cfg)
        finally:
            conn.close()

    return {"changed": len(entries), "undo": _remember_undo(cfg, entries)}


def undo_bulk(cfg: Settings, token: str) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        with sqlite.writing(conn):
            entries = sqlite.take_undo_batch(conn, token)
    finally:
        conn.close()
    if entries is None:
        raise EngramError("that undo is no longer available")

    restored = 0
    trash = cfg.vault / ".engram-trash"
    for entry in entries:
        if entry.get("moved_to"):
            current = resolve_note(cfg, entry["moved_to"])
            if current.is_file():
                current.unlink()
        if entry.get("trashed"):
            leftover = trash / entry["trashed"]
            if leftover.is_file():
                leftover.unlink()
        write_note(cfg, entry["path"], entry["content"])
        restored += 1

    return {"restored": restored}
