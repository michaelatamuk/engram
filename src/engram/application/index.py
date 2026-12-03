"""Bring the SQLite index in line with the vault.

This module owns file indexing, the embedding-model identity checks and the
search-side records that hang off a file: entities, events and highlights.
It never imports the write-side property or note modules.
"""

from __future__ import annotations

import hashlib
import json
import threading
from datetime import date
from pathlib import Path

from .. import aliases as alias_map
from ..config import Settings
from ..core import chunk as core_chunk
from ..core import entities as core_entities
from ..core import links as core_links
from ..core import simhash as core_simhash
from ..core.errors import IndexStale
from ..core.text.properties import property_rows
from ..log import get
from ..parse import SUPPORTED, read_document
from ..providers import embeddings, llm
from ..store import sqlite, vectors
from .clock import now

log = get("application.index")

EXCLUDED_PARTS = {".engram-trash", ".git", ".obsidian", "node_modules", ".venv"}

STARTER_NOTE = """# Welcome

This vault is empty. Write `.md` files here, then run:

```bash
engram ingest
engram find "something you wrote"
```
"""


def ensure_vault(cfg: Settings) -> Path:
    vault = cfg.vault
    if not vault.exists():
        vault.mkdir(parents=True, exist_ok=True)
        (vault / "README.md").write_text(STARTER_NOTE, encoding="utf-8")
    return vault


def model_key(cfg: Settings) -> str:
    return f"{cfg.embed_backend}:{cfg.embed_model}:{cfg.embed_dim}"


_CHECKED: set[tuple[str, str]] = set()


def ensure_model(conn, cfg: Settings) -> None:
    """Search must not silently compare vectors from two different models."""
    key = (str(cfg.db_path), model_key(cfg))
    if key in _CHECKED:
        return
    stored = sqlite.meta_get(conn, "embed_model")
    if stored is not None and stored != model_key(cfg):
        raise IndexStale(
            f"index was built with {stored!r}, config now says {model_key(cfg)!r}. "
            "Run `engram ingest --reset`."
        )
    _CHECKED.add(key)


def floor_score(cfg: Settings) -> float:
    """Minimum vector score when keyword search found nothing.

    The hash stub produces exactly zero for unrelated text, so a small floor
    removes noise there. Real embeddings have a high baseline similarity and
    get no floor unless one is configured.
    """
    if cfg.min_score is not None:
        return cfg.min_score
    return 0.05 if cfg.embed_backend == "hash" else 0.0


def check_model(conn, cfg: Settings) -> None:
    stored = sqlite.meta_get(conn, "embed_model")
    current = model_key(cfg)
    if stored is None:
        sqlite.meta_set(conn, "embed_model", current)
        return
    if stored != current:
        raise IndexStale(
            f"index was built with {stored!r}, config now says {current!r}. "
            "Run `engram ingest --reset`."
        )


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

    row = sqlite.find_file(conn, rel)
    if row and row["sha"] == sha and not full:
        counters["unchanged"] += 1
        return rel

    document = read_document(path)
    pieces = core_chunk.split(document.text, cfg.chunk_size, cfg.chunk_overlap)
    file_id, created = sqlite.save_file(conn, rel, mtime, sha, document.created)
    sqlite.replace_tags(conn, file_id, document.tags)
    sqlite.replace_properties(conn, rel, property_rows(document.meta))
    reanchor_highlights(conn, rel, document.text)
    record_entities(conn, cfg, rel, document)
    record_event(conn, "note.added" if created else "note.updated", rel)

    parsed_links = core_links.parse(document.text)
    sqlite.replace_links(
        conn,
        rel,
        [
            (core_links.normalise(link.target), link.anchor, link.alias)
            for link in parsed_links
        ],
    )
    sqlite.add_revision(
        conn, rel, sha, raw.decode("utf-8", errors="replace"), now()
    )
    sqlite.prune_revisions(conn, rel, cfg.revisions_keep)

    if created:
        created_by_sha[sha] = rel
    else:
        sqlite.drop_chunks(conn, file_id)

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

        chunk_id = sqlite.add_chunk(
            conn,
            file_id,
            order,
            piece.heading,
            piece.text,
            core_simhash.to_signed(core_simhash.simhash(core_chunk.body_of(piece))),
            start_off,
            end_off,
        )
        sqlite.put_vector(conn, chunk_id, len(vector), vectors.pack(vector))
        counters["chunks"] += 1

    for highlight_row in sqlite.highlights_for(conn, rel):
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
        for row in sqlite.all_files(conn):
            if row["path"] in seen:
                continue
            sqlite.delete_file(conn, int(row["id"]))
            sqlite.orphan_highlights(conn, row["path"])
            sqlite.replace_mentions(conn, row["path"], [])
            record_event(conn, "note.removed", row["path"])
            # Same bytes under a new name is a rename, not a deletion.
            key = "renamed" if row["sha"] in created_by_sha else "removed"
            if key == "renamed":
                sqlite.rename_link_target(
                    conn,
                    core_links.normalise(row["path"]),
                    core_links.normalise(created_by_sha[row["sha"]]),
                )
            counters[key] += 1

    conn.commit()
    return counters


ENTITY_PROMPT = """List the named entities in the passage: people, teams, projects,
products and systems. One per line, lowercase, no numbering, no commentary.
Skip generic words and sentence starts."""


def entity_names(cfg: Settings, document) -> list[str]:
    if cfg.entities == "llm" and cfg.memory:
        try:
            answer = llm.chat(
                ENTITY_PROMPT, document.text[:4000], cfg, purpose="entities"
            )
            names = [
                line.strip(" -•\t.").lower()
                for line in answer.splitlines()
                if line.strip()
            ]
            names = [name for name in names if 2 < len(name) < 60][:12]
            if names:
                return sorted(set(names))
        except Exception as exc:  # noqa: BLE001 - fall back to the rules
            log.warning("entity extraction failed (%s), using rules", exc)

    return core_entities.extract(
        document.text, document.tags, alias_map.load(cfg.aliases)
    )


def refresh_salience(conn, entity_id: int) -> None:
    rows = conn.execute(
        "SELECT created FROM mentions WHERE entity_id = ?", (entity_id,)
    ).fetchall()
    dates = sorted(str(row[0])[:10] for row in rows if row[0])

    recency = 1.0
    if dates:
        try:
            days = (date.today() - date.fromisoformat(dates[-1])).days
        except ValueError:
            days = 0
        recency = 0.5 ** (max(days, 0) / 90)

    pinned = sqlite.entity_pinned(conn, entity_id)
    value = recency * len(rows) * (2.0 if pinned else 1.0)
    sqlite.set_salience(conn, entity_id, round(value, 4))


def record_entities(conn, cfg: Settings, rel: str, document) -> int:
    if not cfg.memory:
        return 0

    names = entity_names(cfg, document)
    snippet = " ".join(document.text.split())[:200]
    created = (document.created or now())[:10]

    entries: list[tuple[int, str, str | None]] = []
    for name in names:
        entity_id = sqlite.upsert_entity(conn, name, name)
        entries.append((entity_id, snippet, created))

    sqlite.replace_mentions(conn, rel, entries)
    for entity_id, _, _ in entries:
        refresh_salience(conn, entity_id)
    return len(entries)


def record_event(conn, kind: str, ref: str, payload: dict | None = None) -> None:
    sqlite.add_event(conn, now(), kind, ref, json.dumps(payload or {}))


def reanchor_highlights(conn, rel: str, body: str) -> None:
    """Move highlight offsets after an edit; never delete an orphan."""
    for row in sqlite.highlights_for(conn, rel):
        quote = row["quote"]
        old = row["start_off"]
        positions: list[int] = []
        cursor = 0
        while True:
            found = body.find(quote, cursor)
            if found < 0:
                break
            positions.append(found)
            cursor = found + 1

        chosen: int | None = None
        if old is not None and old in positions:
            chosen = old
        elif len(positions) == 1:
            chosen = positions[0]
        elif old is not None:
            near = [p for p in positions if abs(p - old) <= 80]
            if len(near) == 1:
                chosen = near[0]

        if chosen is None:
            sqlite.update_highlight_anchor(conn, int(row["id"]), None, None, True)
        else:
            sqlite.update_highlight_anchor(
                conn, int(row["id"]), chosen, chosen + len(quote), False
            )


def index_highlight(
    conn,
    cfg: Settings,
    rel: str,
    highlight_id: int,
    quote: str,
    comment: str = "",
) -> None:
    """Highlights are ordinary chunks, so search and citations see them."""
    row = sqlite.find_file(conn, rel)
    if row is None:
        return
    existing = sqlite.chunk_for_highlight(conn, highlight_id)
    if existing is not None:
        sqlite.delete_chunk(conn, int(existing["id"]))
    text = f"Highlight from {rel}: {quote.strip()}"
    if comment.strip():
        text += f"\n{comment.strip()}"
    vector = embeddings.embed([text], cfg)[0]
    chunk_id = sqlite.add_chunk(
        conn,
        int(row["id"]),
        100_000 + highlight_id,
        "Highlight",
        text,
        core_simhash.to_signed(core_simhash.simhash(text)),
        None,
        None,
        highlight_id=highlight_id,
    )
    sqlite.put_vector(conn, chunk_id, len(vector), vectors.pack(vector))
