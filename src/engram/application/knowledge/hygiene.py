"""Vault health: duplicates, missing/broken links, orphans and stale notes."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from pathlib import Path

from ...config import Settings
from ...core import links as core_links
from ...store.sqlite import catalog as catalog_store
from ...store.sqlite import notes as note_store
from ...store.sqlite import proposals as proposal_store
from .links import broken_links

STALE_DAYS = 90
LIMIT = 50


def report(conn, cfg: Settings, stale_days: int = STALE_DAYS) -> dict:
    files = catalog_store.all_files(conn)
    links = note_store.all_links(conn)
    proposals = proposal_store.pending_proposals(conn)
    broken = broken_links(conn, cfg)

    duplicates = [
        {
            "id": row["id"],
            "keep": str(payload.get("keep", "")),
            "drop": str(payload.get("drop", "")),
        }
        for row in proposals
        if row["kind"] == "merge"
        for payload in [json.loads(row["payload"])]
    ]
    missing = [
        {
            "id": row["id"],
            "src": str(payload.get("src", "")),
            "dst": str(payload.get("dst", "")),
        }
        for row in proposals
        if row["kind"] == "link"
        for payload in [json.loads(row["payload"])]
    ]

    keys: dict[str, str] = {}
    for row in files:
        keys.setdefault(Path(row["path"]).stem.lower(), row["path"])
        keys.setdefault(core_links.normalise(row["path"]), row["path"])
    referenced = {row["src"] for row in links} | {
        keys.get(row["dst"], row["dst"]) for row in links
    }
    orphans = sorted(
        row["path"]
        for row in files
        if row["path"] not in referenced
        and not row["path"].startswith(("notes/digest/", "notes/research/"))
    )

    cutoff = time.time() - max(stale_days, 1) * 86_400
    stale_rows = conn.execute("SELECT path, mtime FROM files").fetchall()
    stale = [
        {
            "path": row["path"],
            "modified": datetime.fromtimestamp(
                row["mtime"], UTC
            ).isoformat(timespec="seconds"),
        }
        for row in sorted(stale_rows, key=lambda item: item["mtime"])
        if row["mtime"] < cutoff
    ]

    return {
        "files": len(files),
        "duplicates": duplicates[:LIMIT],
        "missing_links": missing[:LIMIT],
        "broken_links": broken[:LIMIT],
        "orphans": orphans[:LIMIT],
        "stale": stale[:LIMIT],
        "counts": {
            "duplicates": len(duplicates),
            "missing_links": len(missing),
            "broken_links": len(broken),
            "orphans": len(orphans),
            "stale": len(stale),
        },
    }

