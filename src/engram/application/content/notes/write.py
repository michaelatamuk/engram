"""The single note write path: atomic write, revision, reindex, sha check."""

from __future__ import annotations

import hashlib

from ....config import Settings
from ....core.errors import Conflict
from ....store import sqlite
from ...content.indexing.ingest import INGEST_LOCK, index_file
from .paths import resolve_note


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
