"""Bulk tag, move and trash with an exact undo snapshot."""

from __future__ import annotations

import uuid
from pathlib import Path

from ....config import Settings
from ....core.errors import Conflict, EngramError
from ....parse import frontmatter
from ....store import sqlite
from ....store.sqlite import jobs as job_store
from ...clock import now
from ...content.indexing.ingest import ingest
from .lifecycle import delete_note
from .paths import resolve_note
from .tags import set_tags
from .write import write_note


def _remember_undo(cfg: Settings, entries: list[dict]) -> str:
    token = uuid.uuid4().hex[:12]
    conn = sqlite.connect(cfg.db_path)
    try:
        with sqlite.writing(conn):
            job_store.add_undo_batch(conn, token, entries, now())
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
            entries = job_store.take_undo_batch(conn, token)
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
