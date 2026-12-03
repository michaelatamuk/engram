"""Delete, trash, restore, history and rename."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from ....config import Settings
from ....core import links as core_links
from ....core.errors import EngramError
from ....store import sqlite
from ....store.sqlite import notes as note_store
from ...content.indexing.ingest import ingest
from .paths import resolve_note
from .write import write_note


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
            for row in note_store.revisions(conn, rel)
        ]
    finally:
        conn.close()


def restore_revision(cfg: Settings, rel: str, sha: str) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        content = note_store.revision_content(conn, rel, sha)
    finally:
        conn.close()

    if content is None:
        raise EngramError(f"no revision {sha!r} for {rel}")
    return write_note(cfg, rel, content)


def rename_note(cfg: Settings, old: str, new: str) -> dict:
    """Move a note, rewrite inbound wikilinks and reindex."""
    source = resolve_note(cfg, old)
    if not source.is_file():
        raise EngramError(f"not found: {old}")

    target = resolve_note(cfg, new)
    if target.exists():
        raise EngramError(f"target already exists: {new}")

    keys = {core_links.normalise(old), Path(old).stem.lower()}
    new_target = new.replace("\\", "/")
    if new_target.lower().endswith(".md"):
        new_target = new_target[:-3]

    conn = sqlite.connect(cfg.db_path)
    try:
        sources = {row["src"] for row in note_store.links_to(conn, keys)}
    finally:
        conn.close()

    for rel in sources:
        path = resolve_note(cfg, rel)
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        updated, changed = core_links.rewrite_targets(text, keys, new_target)
        if changed:
            path.write_text(updated, encoding="utf-8")

    target.parent.mkdir(parents=True, exist_ok=True)
    source.replace(target)

    conn = sqlite.connect(cfg.db_path)
    try:
        ingest(conn, cfg)
    finally:
        conn.close()
    return {"path": new}
