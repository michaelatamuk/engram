"""Bring the SQLite index in line with the vault."""

from __future__ import annotations

import hashlib
import threading
from pathlib import Path

from ....config import Settings
from ....core import chunk as core_chunk
from ....core import links as core_links
from ....core import simhash as core_simhash
from ....core.text.properties import property_rows
from ....parse import SUPPORTED, read_document
from ....providers import embeddings
from ....store import vectors
from ....store.sqlite import catalog as catalog_store
from ....store.sqlite import highlights as highlight_store
from ....store.sqlite import memory as memory_store
from ....store.sqlite import notes as note_store
from ...clock import now
from .entities import record_entities, record_event
from .highlights import index_highlight, reanchor_highlights
from .models import check_model
from .vault import EXCLUDED_PARTS, ensure_vault

INGEST_LOCK = threading.Lock()


def ingest(
    conn, cfg: Settings, full: bool = False, reconcile: bool = True
) -> dict[str, int]:
    """Serialise ingest: the watcher and a manual run must not interleave."""
    with INGEST_LOCK:
        return _ingest(conn, cfg, full, reconcile)


def index_file(
    conn,
    cfg: Settings,
    path: Path,
    vault: Path,
    counters: dict[str, int],
    created_by_sha: dict[str, str],
    full: bool = False,
) -> str | None:
    """Index one file. The full reconcile remains a separate pass."""
    if not path.is_file() or path.suffix.lower() not in SUPPORTED:
        return None

    path = path.resolve()
    vault = vault.resolve()
    parts = path.relative_to(vault).parts
    if any(part in EXCLUDED_PARTS for part in parts):
        return None
    rel = str(path.relative_to(vault)).replace("\\", "/")

    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    mtime = path.stat().st_mtime

    row = catalog_store.find_file(conn, rel)
    if row and row["sha"] == sha and not full:
        counters["unchanged"] += 1
        return rel

    document = read_document(path)
    pieces = core_chunk.split(document.text, cfg.chunk_size, cfg.chunk_overlap)
    file_id, created = catalog_store.save_file(conn, rel, mtime, sha, document.created)
    catalog_store.replace_tags(conn, file_id, document.tags)
    note_store.replace_properties(conn, rel, property_rows(document.meta))
    reanchor_highlights(conn, rel, document.text)
    record_entities(conn, cfg, rel, document)
    record_event(conn, "note.added" if created else "note.updated", rel)

    parsed_links = core_links.parse(document.text)
    note_store.replace_links(
        conn,
        rel,
        [
            (core_links.normalise(link.target), link.anchor, link.alias)
            for link in parsed_links
        ],
    )
    note_store.add_revision(
        conn, rel, sha, raw.decode("utf-8", errors="replace"), now()
    )
    note_store.prune_revisions(conn, rel, cfg.revisions_keep)

    if created:
        created_by_sha[sha] = rel
    else:
        catalog_store.drop_chunks(conn, file_id)

    if not pieces:
        counters["emptied"] += 1
        return rel

    counters["new" if created else "updated"] += 1

    encoded = embeddings.embed([piece.text for piece in pieces], cfg)
    cursor = 0
    for order, (piece, vector) in enumerate(zip(pieces, encoded, strict=True)):
        body = core_chunk.body_of(piece)
        start = document.text.find(body, cursor)
        if start < 0:
            start = document.text.find(body)
        if start < 0:
            start_off: int | None = None
            end_off: int | None = None
        else:
            start_off = start
            end_off = start + len(body)
            cursor = start + 1

        chunk_id = catalog_store.add_chunk(
            conn,
            file_id,
            order,
            piece.heading,
            piece.text,
            core_simhash.to_signed(core_simhash.simhash(core_chunk.body_of(piece))),
            start_off,
            end_off,
        )
        catalog_store.put_vector(conn, chunk_id, len(vector), vectors.pack(vector))
        counters["chunks"] += 1

    for highlight_row in highlight_store.highlights_for(conn, rel):
        index_highlight(
            conn,
            cfg,
            rel,
            int(highlight_row["id"]),
            highlight_row["quote"],
            highlight_row["comment"],
        )
    return rel


def _ingest(
    conn, cfg: Settings, full: bool = False, reconcile: bool = True
) -> dict[str, int]:
    """Bring the index in line with the vault.

    The index mirrors the vault: anything that disappeared, was emptied or was
    renamed must stop being searchable. Without this, deleted notes stay
    retrievable forever and renames duplicate.
    """
    check_model(conn, cfg)
    vault = ensure_vault(cfg)

    counters = {
        "new": 0,
        "updated": 0,
        "unchanged": 0,
        "emptied": 0,
        "removed": 0,
        "renamed": 0,
        "chunks": 0,
    }
    seen: set[str] = set()
    created_by_sha: dict[str, str] = {}

    for path in sorted(vault.rglob("*")):
        rel = index_file(
            conn, cfg, path, vault, counters, created_by_sha, full=full
        )
        if rel is not None:
            seen.add(rel)

    if reconcile:
        for row in catalog_store.all_files(conn):
            if row["path"] in seen:
                continue
            catalog_store.delete_file(conn, int(row["id"]))
            highlight_store.orphan_highlights(conn, row["path"])
            memory_store.replace_mentions(conn, row["path"], [])
            record_event(conn, "note.removed", row["path"])
            # Same bytes under a new name is a rename, not a deletion.
            key = "renamed" if row["sha"] in created_by_sha else "removed"
            if key == "renamed":
                note_store.rename_link_target(
                    conn,
                    core_links.normalise(row["path"]),
                    core_links.normalise(created_by_sha[row["sha"]]),
                )
            counters[key] += 1

    conn.commit()
    return counters
