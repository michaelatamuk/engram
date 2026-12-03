"""Cheap vault signature and the poll that ingests on change."""

from __future__ import annotations

import json
from pathlib import Path

from ... import api
from ...config import Settings
from ...log import get
from ...store import sqlite
from ...store.sqlite import meta as meta_store

log = get("watch")

SIGNATURE_KEY = "watch_signature"


def signature(vault: Path) -> tuple[int, float, int]:
    """Cheap fingerprint of the tree: file count, newest mtime, total size."""
    count = 0
    newest = 0.0
    size = 0
    for path in vault.rglob("*"):
        if not path.is_file():
            continue
        try:
            stat = path.stat()
        except OSError:
            continue
        count += 1
        newest = max(newest, stat.st_mtime)
        size += stat.st_size
    return count, round(newest, 3), size


def poll(cfg: Settings) -> dict[str, int] | None:
    """Ingest if the vault changed since the last poll. Returns counters or None."""
    current = list(signature(cfg.vault))
    conn = sqlite.connect(cfg.db_path)
    try:
        stored = meta_store.meta_get(conn, SIGNATURE_KEY)
        if stored is not None and json.loads(stored) == current:
            return None

        counters = api.ingest(conn, cfg)
        meta_store.meta_set(
            conn, SIGNATURE_KEY, json.dumps(list(signature(cfg.vault)))
        )
        conn.commit()
        log.debug("watch: %s", counters)
        return counters
    finally:
        conn.close()
