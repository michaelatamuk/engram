"""Use cases: the seam where core logic meets storage and providers.

Interfaces (CLI, web, MCP) call these functions and nothing else.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import yaml

from . import aliases as alias_map
from .config import Settings
from .core import answer as core_answer
from .core import chunk as core_chunk
from .core import entities as core_entities
from .core import links as core_links
from .core import query as core_query
from .core import search as core_search
from .core import simhash as core_simhash
from .core import tasks as core_tasks
from .core.errors import Conflict, EngramError, IndexStale
from .log import get
from .parse import SUPPORTED, Document, frontmatter, read_document
from .parse import url as url_reader
from .parse.importers import enex as enex_importer
from .parse.importers import tree as tree_importer
from .providers import embeddings, llm
from .providers import rerank as reranker
from .store import sqlite, vectors

log = get("api")

EXCLUDED_PARTS = {".engram-trash", ".git", ".obsidian", "node_modules", ".venv"}

STARTER_NOTE = """# Welcome

This vault is empty. Write `.md` files here, then run:

```bash
engram ingest
engram find "something you wrote"
```
"""


def _as_matrix(rows: list[list[float]]) -> Any:
    """Keep vectors as one array so a query does not rebuild it every time."""
    try:
        import numpy as np
    except ImportError:
        return rows
    return np.asarray(rows, dtype="float32")


class VectorCache:
    """All vectors in memory, invalidated by a cheap (db, count, top-id) stamp."""
    def __init__(self) -> None:
        self._stamp: tuple | None = None
        self.ids: list[int] = []
        self.matrix: Any = []
        self.file_of: dict[int, int] = {}

    def load(self, conn, db_key: str) -> tuple[list[int], Any]:
        stamp, rows = sqlite.all_vectors(conn)
        token = (db_key, stamp)
        if token != self._stamp:
            self.ids = [chunk_id for chunk_id, _, _ in rows]
            self.file_of = {chunk_id: file_id for chunk_id, file_id, _ in rows}
            self.matrix = _as_matrix([vectors.unpack(blob) for _, _, blob in rows])
            self._stamp = token
        return self.ids, self.matrix


_cache = VectorCache()


def ensure_vault(cfg: Settings) -> Path:
    vault = cfg.vault
    if not vault.exists():
        vault.mkdir(parents=True, exist_ok=True)
        (vault / "README.md").write_text(STARTER_NOTE, encoding="utf-8")
    return vault


def _model_key(cfg: Settings) -> str:
    return f"{cfg.embed_backend}:{cfg.embed_model}:{cfg.embed_dim}"


_CHECKED: set[tuple[str, str]] = set()


def _ensure_model(conn, cfg: Settings) -> None:
    """Search must not silently compare vectors from two different models."""
    key = (str(cfg.db_path), _model_key(cfg))
    if key in _CHECKED:
        return
    stored = sqlite.meta_get(conn, "embed_model")
    if stored is not None and stored != _model_key(cfg):
        raise IndexStale(
            f"index was built with {stored!r}, config now says {_model_key(cfg)!r}. "
            "Run `engram ingest --reset`."
        )
    _CHECKED.add(key)


def _floor(cfg: Settings) -> float:
    """Minimum vector score when keyword search found nothing.

    The hash stub produces exactly zero for unrelated text, so a small floor
    removes noise there. Real embeddings have a high baseline similarity and
    get no floor unless one is configured.
    """
    if cfg.min_score is not None:
        return cfg.min_score
    return 0.05 if cfg.embed_backend == "hash" else 0.0


def _check_model(conn, cfg: Settings) -> None:
    stored = sqlite.meta_get(conn, "embed_model")
    current = _model_key(cfg)
    if stored is None:
        sqlite.meta_set(conn, "embed_model", current)
        return
    if stored != current:
        raise IndexStale(
            f"index was built with {stored!r}, config now says {current!r}. "
            "Run `engram ingest --reset`."
        )


_INGEST_LOCK = threading.Lock()


def ingest(
    conn, cfg: Settings, full: bool = False, reconcile: bool = True
) -> dict[str, int]:
    """Serialise ingest: the watcher and a manual run must not interleave."""
    with _INGEST_LOCK:
        return _ingest(conn, cfg, full, reconcile)


def _ingest(
    conn, cfg: Settings, full: bool = False, reconcile: bool = True
) -> dict[str, int]:
    """Bring the index in line with the vault.

    The index mirrors the vault: anything that disappeared, was emptied or was
    renamed must stop being searchable. Without this, deleted notes stay
    retrievable forever and renames duplicate.
    """
    _check_model(conn, cfg)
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
        if not path.is_file() or path.suffix.lower() not in SUPPORTED:
            continue

        parts = path.relative_to(vault).parts
        if any(part in EXCLUDED_PARTS for part in parts):
            continue

        rel = str(path.relative_to(vault)).replace("\\", "/")
        seen.add(rel)

        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        mtime = path.stat().st_mtime

        row = sqlite.find_file(conn, rel)
        if row and row["sha"] == sha and not full:
            counters["unchanged"] += 1
            continue

        document = read_document(path)
        pieces = core_chunk.split(document.text, cfg.chunk_size, cfg.chunk_overlap)
        file_id, created = sqlite.save_file(
            conn, rel, mtime, sha, document.created
        )
        sqlite.replace_tags(conn, file_id, document.tags)
        _record_entities(conn, cfg, rel, document)
        _record_event(conn, "note.added" if created else "note.updated", rel)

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
            conn, rel, sha, raw.decode("utf-8", errors="replace"), _now()
        )
        sqlite.prune_revisions(conn, rel, cfg.revisions_keep)

        if created:
            created_by_sha[sha] = rel
        else:
            sqlite.drop_chunks(conn, file_id)

        if not pieces:
            counters["emptied"] += 1
            continue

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
                core_simhash.to_signed(
                    core_simhash.simhash(core_chunk.body_of(piece))
                ),
                start_off,
                end_off,
            )
            sqlite.put_vector(conn, chunk_id, len(vector), vectors.pack(vector))
            counters["chunks"] += 1

    if reconcile:
        for row in sqlite.all_files(conn):
            if row["path"] in seen:
                continue
            sqlite.delete_file(conn, int(row["id"]))
            sqlite.replace_mentions(conn, row["path"], [])
            _record_event(conn, "note.removed", row["path"])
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


def _search_variants(text: str, cfg: Settings) -> list[str]:
    """Rule-based by default; a model may propose variants when asked."""
    if cfg.rewrite == "off":
        return [text]

    mapping = alias_map.load(cfg.aliases)
    if cfg.rewrite == "llm":
        try:
            answer = llm.chat(
                "Turn the question into up to three short search queries. "
                "One per line, no numbering, no commentary.",
                text,
                cfg,
            )
            lines = [
                line.strip(" -•\t0123456789.")
                for line in answer.splitlines()
                if line.strip()
            ]
            lines = [line for line in lines if line][:3]
            if lines:
                return lines
        except Exception as exc:  # noqa: BLE001 - fall back to the rules
            log.warning("query rewriting failed (%s), using rules", exc)

    return core_query.variants(text, mapping)


def search(
    conn,
    cfg: Settings,
    query: str,
    k: int = 5,
    pool: int = 40,
    explain: bool = False,
) -> list[dict]:
    results = _search(conn, cfg, query, k, pool, explain)
    try:
        sqlite.log_query(conn, _now(), query, "search", len(results))
        conn.commit()
    except Exception as exc:  # noqa: BLE001 - logging must not break search
        log.warning("could not log the query: %s", exc)
    return results


def _search(
    conn,
    cfg: Settings,
    query: str,
    k: int = 5,
    pool: int = 40,
    explain: bool = False,
) -> list[dict]:
    _ensure_model(conn, cfg)

    parsed = core_query.parse(query)
    if not parsed.text:
        return []

    allowed: set[int] | None = None
    if parsed.filters.any():
        allowed = sqlite.file_ids_for(
            conn,
            path=parsed.filters.path,
            tags=parsed.filters.tags,
            after=parsed.filters.after,
            before=parsed.filters.before,
        )
        if allowed is not None and not allowed:
            return []

    ids, matrix = _cache.load(conn, str(cfg.db_path))
    file_of = _cache.file_of

    variants = _search_variants(parsed.text, cfg)
    vector_rankings: list[list[int]] = []
    fts_rankings: list[list[int]] = []
    score_by_id: dict[int, float] = {}
    best_score = 0.0
    fetch = pool * 4 if allowed is not None else pool

    for variant in variants:
        if len(matrix) > 0:
            query_vec = embeddings.embed([variant], cfg)[0]
            scores = vectors.cosine(query_vec, matrix)
            order = sorted(
                range(len(scores)), key=scores.__getitem__, reverse=True
            )[:fetch]

            ranking: list[int] = []
            for index in order:
                chunk_id = ids[index]
                if allowed is not None and file_of.get(chunk_id) not in allowed:
                    continue
                ranking.append(chunk_id)
                score_by_id.setdefault(chunk_id, scores[index])
                best_score = max(best_score, scores[index])
                if len(ranking) >= pool:
                    break
            vector_rankings.append(ranking)

        fts_rankings.append(
            [
                chunk_id
                for chunk_id in sqlite.fts_search(
                    conn, core_search.fts_query(variant), fetch
                )
                if allowed is None or file_of.get(chunk_id) in allowed
            ][:pool]
        )

    # A query that matches nothing must return nothing, not the least-bad chunk.
    if not any(fts_rankings):
        if not score_by_id:
            return []
        if best_score < _floor(cfg):
            return []

    fused = core_search.rrf_fuse(vector_rankings + fts_rankings)
    best = core_search.order(fused, pool)
    rows = {row["id"]: row for row in sqlite.load_hits(conn, best)}

    vector_rank = vector_rankings[0] if vector_rankings else []
    fts_rank = fts_rankings[0] if fts_rankings else []

    vector_position = {
        chunk_id: index + 1 for index, chunk_id in enumerate(vector_rank)
    }
    fts_position = {chunk_id: index + 1 for index, chunk_id in enumerate(fts_rank)}

    results: list[dict] = []
    for chunk_id in best:
        row = rows.get(chunk_id)
        if row is None:
            continue
        heading = row["heading"] or ""
        body = row["text"]
        if heading and body.startswith(heading):
            body = body[len(heading):].lstrip()
        item = {
            "id": chunk_id,
            "path": row["path"],
            "heading": heading,
            "text": row["text"],
            "cosine": round(score_by_id.get(chunk_id, 0.0), 4),
            "rrf": round(fused[chunk_id], 5),
            "snippet": " ".join(body.split())[:280],
            "simhash": row["simhash"],
            "start": row["start_off"],
            "end": row["end_off"],
        }
        if explain:
            item["vector_rank"] = vector_position.get(chunk_id)
            item["fts_rank"] = fts_position.get(chunk_id)
        results.append(item)

    # Near-identical passages are one result, not five.
    results = core_simhash.dedupe(results, distance=3)

    if cfg.salience and len(results) > 1:
        weights = sqlite.path_salience(conn)
        results.sort(
            key=lambda item: item["rrf"] + 0.002 * weights.get(item["path"], 0.0),
            reverse=True,
        )

    if cfg.rerank and len(results) > 1:
        head = reranker.rerank(parsed.text, results[: cfg.rerank_top], cfg)
        results = head + results[cfg.rerank_top:]

    return results[:k]


def matches(conn, cfg: Settings, query: str) -> dict:
    """Exhaustive literal search: every occurrence, not the best five.

    Reads the files from the vault so the count is exact even with overlapping
    chunks. This is the expensive mode; it is not on the answer path.
    """
    parsed = core_query.parse(query)
    term = parsed.text
    if not term:
        return {"term": "", "total": 0, "files": [], "scanned": 0}

    allowed: set[int] | None = None
    if parsed.filters.any():
        allowed = sqlite.file_ids_for(
            conn,
            path=parsed.filters.path,
            tags=parsed.filters.tags,
            after=parsed.filters.after,
            before=parsed.filters.before,
        )
        if allowed is not None and not allowed:
            return {"term": term, "total": 0, "files": [], "scanned": 0}

    needle = term.lower()
    per_file: dict[str, int] = {}
    scanned = 0

    for row in sqlite.all_files(conn):
        if allowed is not None and row["id"] not in allowed:
            continue
        path = cfg.vault / row["path"]
        try:
            text = read_document(path).text
        except OSError:
            continue
        scanned += 1
        count = text.lower().count(needle)
        if count:
            per_file[row["path"]] = count

    files = [
        {"path": path, "count": count}
        for path, count in sorted(
            per_file.items(), key=lambda pair: pair[1], reverse=True
        )
    ]
    return {
        "term": term,
        "total": sum(per_file.values()),
        "files": files,
        "scanned": scanned,
    }


def answer(
    conn,
    cfg: Settings,
    question: str,
    k: int = 6,
    history: list[dict] | None = None,
) -> dict:
    hits = _search(conn, cfg, question, k=k)
    try:
        sqlite.log_query(conn, _now(), question, "answer", len(hits))
        conn.commit()
    except Exception as exc:  # noqa: BLE001
        log.warning("could not log the question: %s", exc)

    if not hits:
        return {"answer": core_answer.NO_ANSWER, "sources": []}

    text = llm.chat(
        core_answer.SYSTEM,
        core_answer.build_prompt(question, hits, core_answer.new_nonce(), history),
        cfg,
    )
    return {
        "answer": text,
        "sources": [
            {
                "n": index,
                "path": hit["path"],
                "heading": hit["heading"],
                "cosine": hit["cosine"],
            }
            for index, hit in enumerate(hits, start=1)
        ],
    }


def stats(conn, cfg: Settings) -> dict:
    data: dict = dict(sqlite.counts(conn))
    data.update(
        {
            "embedder": f"{cfg.embed_backend}:{cfg.embed_model}",
            "vault": str(cfg.vault),
            "index": str(cfg.db_path),
            "vault_name": cfg.vault.name,
            "obsidian": (cfg.vault / ".obsidian").is_dir(),
        }
    )
    return data


ENTITY_PROMPT = """List the named entities in the passage: people, teams, projects,
products and systems. One per line, lowercase, no numbering, no commentary.
Skip generic words and sentence starts."""


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _entity_names(cfg: Settings, document) -> list[str]:
    if cfg.entities == "llm" and cfg.memory:
        try:
            answer = llm.chat(ENTITY_PROMPT, document.text[:4000], cfg)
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


def _refresh_salience(conn, entity_id: int) -> None:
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


def _record_entities(conn, cfg: Settings, rel: str, document) -> int:
    if not cfg.memory:
        return 0

    names = _entity_names(cfg, document)
    snippet = " ".join(document.text.split())[:200]
    created = (document.created or _now())[:10]

    entries: list[tuple[int, str, str | None]] = []
    for name in names:
        entity_id = sqlite.upsert_entity(conn, name, name)
        entries.append((entity_id, snippet, created))

    sqlite.replace_mentions(conn, rel, entries)
    for entity_id, _, _ in entries:
        _refresh_salience(conn, entity_id)
    return len(entries)


def _record_event(conn, kind: str, ref: str, payload: dict | None = None) -> None:
    sqlite.add_event(conn, _now(), kind, ref, json.dumps(payload or {}))


def memory(conn, cfg: Settings, name: str) -> dict | None:
    """Everything the base remembers about one entity, in time order."""
    key = name.strip().lower()
    row = sqlite.entity_row(conn, key)
    if row is None:
        return None

    mentions = sqlite.entity_mentions(conn, key)
    return {
        "name": row["display"],
        "salience": row["salience"],
        "pinned": bool(row["pinned"]),
        "mentions": [
            {
                "path": mention["path"],
                "created": mention["created"],
                "snippet": mention["snippet"],
            }
            for mention in mentions
        ],
    }


def entities(conn, cfg: Settings, limit: int = 50) -> list[dict]:
    return [
        {
            "name": row["display"],
            "kind": row["kind"],
            "salience": row["salience"],
            "pinned": bool(row["pinned"]),
        }
        for row in sqlite.all_entities(conn, limit)
    ]


def rebuild_entities(conn, cfg: Settings) -> dict[str, int]:
    """Re-extract every entity from the vault. Events are untouched."""
    sqlite.clear_memory(conn)
    entities_count = 0

    for row in sqlite.all_files(conn):
        path = cfg.vault / row["path"]
        try:
            document = read_document(path)
        except OSError:
            continue
        entities_count += _record_entities(conn, cfg, row["path"], document)

    conn.commit()
    return {
        "entities": len(sqlite.all_entities(conn, 10_000)),
        "mentions": entities_count,
    }


_SLUG = re.compile(r"[^a-z0-9]+")


def _slug(text: str, limit: int = 48) -> str:
    slug = _SLUG.sub("-", text.lower()).strip("-")
    return slug[:limit].strip("-") or "capture"


def _front_matter(created: str, source: str, tags: tuple[str, ...]) -> str:
    tag_list = ", ".join(json.dumps(tag, ensure_ascii=False) for tag in tags)
    return (
        "---\n"
        f"created: {json.dumps(created)}\n"
        f"source: {json.dumps(source, ensure_ascii=False)}\n"
        f"tags: [{tag_list}]\n"
        "---\n"
    )


def add_capture(
    cfg: Settings,
    text: str,
    source: str = "text",
    tags: tuple[str, ...] = (),
    title: str | None = None,
    index: bool = True,
) -> dict:
    """Write text into inbox/ and index it. Returns path and duplicate flag."""
    body = text.strip()
    if not body:
        raise EngramError("nothing to capture")

    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    created = datetime.now(UTC).astimezone().isoformat(timespec="seconds")

    conn = sqlite.connect(cfg.db_path)
    try:
        existing = sqlite.find_capture(conn, digest)
        if existing is not None and (cfg.vault / existing["path"]).is_file():
            return {"path": existing["path"], "duplicate": True}

        heading = (title or body.splitlines()[0] or "Capture").strip()[:80]
        rel = f"inbox/{created[:10]}-{_slug(heading)}-{digest[:8]}.md"
        target = cfg.vault / rel
        target.parent.mkdir(parents=True, exist_ok=True)

        content = _front_matter(created, source, tags)
        if not body.lstrip().startswith("#"):
            content += f"# {heading}\n\n"
        content += body + "\n"
        target.write_text(content, encoding="utf-8")

        sqlite.save_capture(conn, digest, rel, created)
        conn.commit()
        if index:
            ingest(conn, cfg)
        return {"path": rel, "duplicate": False}
    finally:
        conn.close()


def triage(cfg: Settings) -> list[dict]:
    inbox = cfg.vault / "inbox"
    if not inbox.is_dir():
        return []

    pending: list[dict] = []
    for path in sorted(inbox.glob("*.md")):
        meta, body = frontmatter.split(
            path.read_text(encoding="utf-8", errors="replace")
        )
        if frontmatter.tags_of(meta):
            continue
        title = next(
            (line[2:].strip() for line in body.splitlines() if line.startswith("# ")),
            path.stem,
        )
        pending.append(
            {
                "path": str(path.relative_to(cfg.vault)).replace("\\", "/"),
                "title": title,
                "created": str(meta.get("created", "")),
            }
        )
    return pending


def import_folder(cfg: Settings, source: Path, target: str) -> dict[str, int]:
    """Copy a markdown tree into the vault and index it once."""
    counts = tree_importer.import_tree(source, cfg.vault, target)

    conn = sqlite.connect(cfg.db_path)
    try:
        ingest(conn, cfg)
    finally:
        conn.close()
    return counts


def import_evernote(cfg: Settings, path: Path) -> dict[str, int]:
    """Turn an .enex export into inbox notes, deduplicating by content."""
    notes = enex_importer.parse(path)
    imported = 0
    duplicates = 0

    for note in notes:
        text = url_reader.plain_text(note["content"]).strip()
        if not text:
            continue
        result = add_capture(
            cfg,
            text,
            source=f"evernote:{path.name}",
            tags=tuple(tag.lower() for tag in note["tags"]),
            title=note["title"],
            index=False,
        )
        if result["duplicate"]:
            duplicates += 1
        else:
            imported += 1

    conn = sqlite.connect(cfg.db_path)
    try:
        ingest(conn, cfg)
    finally:
        conn.close()

    return {"notes": len(notes), "imported": imported, "duplicates": duplicates}


def evaluate_entities(cfg: Settings, path: Path) -> dict:
    """Precision and recall of entity extraction on a labelled YAML file."""
    cases = yaml.safe_load(path.read_text(encoding="utf-8")) or []

    hits = 0
    predicted_total = 0
    expected_total = 0

    for case in cases:
        document = Document(
            text=str(case.get("text", "")),
            tags=tuple(case.get("tags", ())),
        )
        predicted = set(_entity_names(cfg, document))
        expected = {str(name).lower() for name in case.get("entities", [])}
        hits += len(predicted & expected)
        predicted_total += len(predicted)
        expected_total += len(expected)

    return {
        "precision": hits / predicted_total if predicted_total else 1.0,
        "recall": hits / expected_total if expected_total else 1.0,
        "cases": len(cases),
    }


# --------------------------------------------------------------- notes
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
        ingest(conn, cfg)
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


def backlinks(conn, rel: str) -> list[dict]:
    key = core_links.normalise(rel)
    stem = Path(rel).stem.lower()
    return [
        {"src": row["src"], "alias": row["alias"]}
        for row in sqlite.links_to(conn, {key, stem})
    ]


def outgoing(conn, rel: str) -> list[dict]:
    return [
        {"dst": row["dst"], "anchor": row["anchor"], "alias": row["alias"]}
        for row in sqlite.links_from(conn, rel)
    ]


def broken_links(conn, cfg: Settings) -> list[dict]:
    keys: set[str] = set()
    for row in sqlite.all_files(conn):
        keys.add(core_links.normalise(row["path"]))
        keys.add(Path(row["path"]).stem.lower())

    return [
        {"src": row["src"], "dst": row["dst"]}
        for row in sqlite.all_links(conn)
        if row["dst"] not in keys
    ]


# ------------------------------------------------------------ proposals
def _signature(kind: str, payload: dict) -> str:
    body = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(f"{kind}:{body}".encode()).hexdigest()


def _add(
    conn, kind: str, payload: dict, evidence: list[str], model: str = ""
) -> bool:
    return sqlite.add_proposal(
        conn,
        _signature(kind, payload),
        kind,
        json.dumps(payload, ensure_ascii=False, sort_keys=True),
        json.dumps(evidence, ensure_ascii=False),
        model,
        _now(),
    )


def _already_linked(conn, left: str, right: str) -> bool:
    left_keys = {core_links.normalise(left), Path(left).stem.lower()}
    right_keys = {core_links.normalise(right), Path(right).stem.lower()}

    outgoing = {
        row["dst"] for row in sqlite.links_from(conn, left)
    } | {row["dst"] for row in sqlite.links_from(conn, right)}
    return bool(outgoing & (left_keys | right_keys))


def propose(conn, cfg: Settings) -> dict[str, int]:
    """Generate deterministic proposals: near-duplicate notes and missing links."""
    merges = 0
    links = 0

    files: list[tuple[str, int]] = []
    for row in sqlite.all_files(conn):
        try:
            document = read_document(cfg.vault / row["path"])
        except OSError:
            continue
        pieces = core_chunk.split(document.text, cfg.chunk_size, cfg.chunk_overlap)
        body = " ".join(core_chunk.body_of(piece) for piece in pieces)
        files.append((row["path"], core_simhash.simhash(body)))

    for index, (path_a, hash_a) in enumerate(files):
        for path_b, hash_b in files[index + 1 :]:
            if core_simhash.hamming(hash_a, hash_b) <= 3 and _add(
                conn, "merge", {"keep": path_a, "drop": path_b}, [path_a, path_b]
            ):
                merges += 1

    rows = conn.execute(
        """
        SELECT e.name AS entity, m1.path AS a, m2.path AS b
        FROM mentions m1
        JOIN mentions m2 ON m1.entity_id = m2.entity_id AND m1.path < m2.path
        JOIN entities e ON e.id = m1.entity_id
        LIMIT 200
        """
    ).fetchall()

    for row in rows:
        source, target = row["a"], row["b"]
        if _already_linked(conn, source, target):
            continue
        if _add(
            conn,
            "link",
            {"src": source, "dst": target, "entity": row["entity"]},
            [source, target],
        ):
            links += 1

    conn.commit()
    return {"merges": merges, "links": links}


def proposals(conn) -> list[dict]:
    return [
        {
            "id": row["id"],
            "kind": row["kind"],
            "payload": json.loads(row["payload"]),
            "evidence": json.loads(row["evidence"]),
            "created": row["created"],
        }
        for row in sqlite.pending_proposals(conn)
    ]


def _apply(cfg: Settings, kind: str, payload: dict) -> dict:
    if kind == "link":
        source = str(payload["src"])
        stem = Path(str(payload["dst"])).with_suffix("").as_posix()
        target = resolve_note(cfg, source)
        text = target.read_text(encoding="utf-8")
        if f"[[{stem}]]" in text:
            return {"skipped": "already linked"}
        write_note(cfg, source, text.rstrip() + f"\n\nSee [[{stem}]].\n")
        return {"linked": f"{source} -> {stem}"}

    if kind == "merge":
        drop = str(payload["drop"])
        delete_note(cfg, drop)
        return {"trashed": drop, "kept": str(payload["keep"])}

    return {"skipped": f"unknown kind {kind}"}


def accept_proposal(cfg: Settings, proposal_id: int) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        row = sqlite.proposal(conn, proposal_id)
    finally:
        conn.close()

    if row is None:
        raise EngramError(f"no proposal {proposal_id}")
    if row["status"] != "pending":
        raise EngramError(f"proposal {proposal_id} is already {row['status']}")

    payload = json.loads(row["payload"])
    result = _apply(cfg, row["kind"], payload)

    conn = sqlite.connect(cfg.db_path)
    try:
        sqlite.set_proposal_status(conn, proposal_id, "accepted")
        conn.commit()
    finally:
        conn.close()

    return {"kind": row["kind"], "result": result}


def reject_proposal(cfg: Settings, proposal_id: int) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        sqlite.set_proposal_status(conn, proposal_id, "rejected")
        conn.commit()
    finally:
        conn.close()
    return {"rejected": proposal_id}


# -------------------------------------------------------- contradictions
CONTRADICTION_PROMPT = """Do these two statements contradict each other?

Reply with one word: YES if they cannot both be true, NO otherwise.
Two statements about different things, or one vague and one precise, are NO."""


def judge_contradiction(cfg: Settings, left: str, right: str) -> bool:
    answer = llm.chat(
        CONTRADICTION_PROMPT,
        f"A: {left}\n\nB: {right}",
        cfg,
    )
    return answer.strip().lower().startswith("yes")


def contradictions(conn, cfg: Settings, limit: int = 20) -> list[dict]:
    """Ask the model about pairs of mentions of the same entity.

    Snippets are opening lines, not full notes: this finds contradictions that
    are stated near the top of a note. Deeper comparison belongs to the
    reading view.
    """
    rows = conn.execute(
        """
        SELECT e.name AS name, COUNT(m.id) AS total
        FROM entities e
        JOIN mentions m ON m.entity_id = e.id
        GROUP BY e.id
        HAVING total >= 2
        ORDER BY total DESC
        LIMIT 10
        """
    ).fetchall()

    found: list[dict] = []
    for row in rows:
        mentions = sqlite.entity_mentions(conn, row["name"])
        for index, first in enumerate(mentions):
            for second in mentions[index + 1 :]:
                if len(found) >= limit:
                    return found
                try:
                    if judge_contradiction(cfg, first["snippet"], second["snippet"]):
                        found.append(
                            {
                                "entity": row["name"],
                                "a": {"path": first["path"], "snippet": first["snippet"]},
                                "b": {"path": second["path"], "snippet": second["snippet"]},
                            }
                        )
                except Exception as exc:  # noqa: BLE001 - a model failure must not crash
                    log.warning("contradiction check failed: %s", exc)
                    return found
    return found


def evaluate_contradictions(cfg: Settings, path: Path) -> dict:
    cases = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    true_positive = false_positive = false_negative = 0

    for case in cases:
        predicted = judge_contradiction(cfg, str(case["a"]), str(case["b"]))
        expected = bool(case["contradiction"])
        if predicted and expected:
            true_positive += 1
        elif predicted and not expected:
            false_positive += 1
        elif not predicted and expected:
            false_negative += 1

    precision = (
        true_positive / (true_positive + false_positive)
        if true_positive + false_positive
        else 1.0
    )
    recall = (
        true_positive / (true_positive + false_negative)
        if true_positive + false_negative
        else 1.0
    )
    return {"precision": precision, "recall": recall, "cases": len(cases)}


# ----------------------------------------------------------- resurfacing
DIGEST_DIR = "notes/digest/"


def note_viewed(conn, path: str) -> None:
    sqlite.record_view(conn, path, _now())
    conn.commit()


def related(conn, cfg: Settings, rel: str, k: int = 5) -> list[dict]:
    """Notes near this one by content, plus shared entities as a tie-breaker."""
    ids, matrix = _cache.load(conn, str(cfg.db_path))
    if len(ids) == 0:
        return []

    row = conn.execute("SELECT id FROM files WHERE path = ?", (rel,)).fetchone()
    if row is None:
        return []

    file_of = _cache.file_of
    by_file: dict[int, list[int]] = {}
    for index, chunk_id in enumerate(ids):
        by_file.setdefault(file_of[chunk_id], []).append(index)

    target = int(row["id"])
    if target not in by_file:
        return []

    def centroid(file_id: int) -> list[float]:
        return vectors.mean([matrix[index] for index in by_file[file_id]])

    target_centroid = centroid(target)

    entities_by_path: dict[str, set[str]] = {}
    for mention in conn.execute(
        "SELECT m.path AS path, e.name AS name FROM mentions m "
        "JOIN entities e ON e.id = m.entity_id"
    ).fetchall():
        entities_by_path.setdefault(mention["path"], set()).add(mention["name"])
    target_entities = entities_by_path.get(rel, set())

    paths = {
        int(item["id"]): item["path"]
        for item in conn.execute("SELECT id, path FROM files").fetchall()
    }

    scored: list[dict] = []
    for file_id in by_file:
        if file_id == target:
            continue
        path = paths.get(file_id)
        if path is None:
            continue

        similarity = vectors.cosine(target_centroid, [centroid(file_id)])[0]
        shared = target_entities & entities_by_path.get(path, set())
        bonus = 0.2 * (len(shared) / max(len(target_entities), 1))
        scored.append(
            {
                "path": path,
                "score": round(similarity + bonus, 4),
                "reason": (
                    f"shares {', '.join(sorted(shared))}" if shared else "similar content"
                ),
            }
        )

    scored.sort(key=lambda item: item["score"], reverse=True)
    return scored[:k]


def _digest_paths(conn) -> list[str]:
    return [
        row["path"]
        for row in sqlite.all_files(conn)
        if not row["path"].startswith(DIGEST_DIR)
    ]


def _open_tasks(conn, cfg: Settings, limit: int = 20) -> list[dict]:
    found: list[dict] = []
    for path in _digest_paths(conn):
        try:
            document = read_document(cfg.vault / path)
        except OSError:
            continue
        for task in core_tasks.open_tasks(document.text):
            found.append({"path": path, "task": task})
            if len(found) >= limit:
                return found
    return found


def _on_this_day(conn, now: datetime) -> list[dict]:
    marker = now.strftime("-%m-%d")
    rows = conn.execute(
        "SELECT path, created FROM files WHERE created LIKE ? AND created NOT LIKE ?",
        (f"%{marker}%", f"{now.year}%"),
    ).fetchall()
    return [{"path": row["path"], "created": row["created"]} for row in rows]


def _active_projects(cfg: Settings, recent: list[dict]) -> list[dict]:
    seen: dict[str, set[str]] = {}
    for event in recent:
        path = event["ref"]
        try:
            meta, _ = frontmatter.split(
                (cfg.vault / path).read_text(encoding="utf-8", errors="replace")
            )
        except OSError:
            continue
        project = meta.get("project")
        if project:
            seen.setdefault(str(project), set()).add(path)

    ordered = sorted(seen.items(), key=lambda pair: len(pair[1]), reverse=True)
    return [{"project": name, "notes": len(paths)} for name, paths in ordered]


def _serendipity(conn, now: datetime) -> str | None:
    paths = [path for path in _digest_paths(conn) if not path.startswith("inbox/")]
    if not paths:
        paths = _digest_paths(conn)
    if not paths:
        return None

    recent = (now - timedelta(days=14)).isoformat(timespec="seconds")
    viewed = sqlite.viewed_paths(conn, recent)
    candidates = [path for path in paths if path not in viewed] or paths
    index = (
        int(hashlib.sha256(now.date().isoformat().encode("utf-8")).hexdigest(), 16)
        % len(candidates)
    )
    return sorted(candidates)[index]


def _saved_matches(conn, cfg: Settings) -> list[dict]:
    found: list[dict] = []
    for row in sqlite.saved_searches(conn):
        hits = _search(conn, cfg, row["query"], k=3)
        found.append(
            {
                "name": row["name"],
                "query": row["query"],
                "count": len(hits),
                "top": hits[0]["path"] if hits else None,
            }
        )
        sqlite.touch_saved_search(conn, row["id"], _now())
    conn.commit()
    return found


def digest(conn, cfg: Settings, now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)
    week = (now - timedelta(days=7)).isoformat(timespec="seconds")
    month = (now - timedelta(days=30)).isoformat(timespec="seconds")

    recent = [dict(row) for row in sqlite.events_since(conn, week)][:20]

    return {
        "date": now.date().isoformat(),
        "recent": recent,
        "tasks": _open_tasks(conn, cfg),
        "on_this_day": _on_this_day(conn, now),
        "projects": _active_projects(cfg, recent),
        "zero_results": [
            dict(row) for row in sqlite.zero_result_queries(conn, month)
        ],
        "serendipity": _serendipity(conn, now),
        "saved": _saved_matches(conn, cfg),
    }


def render_digest(data: dict) -> str:
    lines = [f"# Digest {data['date']}", ""]

    def section(title: str, items: list[str]) -> None:
        if not items:
            return
        lines.append(f"## {title}")
        lines.extend(items)
        lines.append("")

    section(
        "Changed recently",
        [f"- {item['ts'][:10]} {item['kind']} {item['ref']}" for item in data["recent"]],
    )
    section(
        "Open tasks",
        [f"- [ ] {item['task']} ({item['path']})" for item in data["tasks"]],
    )
    section(
        "On this day",
        [f"- {item['created'][:10]} {item['path']}" for item in data["on_this_day"]],
    )
    section(
        "Projects in motion",
        [f"- {item['project']} ({item['notes']} notes)" for item in data["projects"]],
    )
    section(
        "Questions with no answer",
        [f"- \"{item['text']}\" ({item['attempts']}x)" for item in data["zero_results"]],
    )
    if data["serendipity"]:
        section("Worth revisiting", [f"- {data['serendipity']}"])
    section(
        "Saved searches",
        [
            f"- {item['name']}: {item['count']} results"
            + (f", top {item['top']}" if item["top"] else "")
            for item in data["saved"]
        ],
    )

    return "\n".join(lines).rstrip() + "\n"


def write_digest(cfg: Settings, data: dict) -> dict:
    return write_note(cfg, f"{DIGEST_DIR}{data['date']}.md", render_digest(data))


def add_saved_search(cfg: Settings, name: str, query: str) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        sqlite.add_saved_search(conn, name, query, _now())
        conn.commit()
    finally:
        conn.close()
    return {"name": name, "query": query}


def saved_searches(cfg: Settings) -> list[dict]:
    conn = sqlite.connect(cfg.db_path)
    try:
        return [
            {
                "name": row["name"],
                "query": row["query"],
                "last_run": row["last_run"],
            }
            for row in sqlite.saved_searches(conn)
        ]
    finally:
        conn.close()


def remove_saved_search(cfg: Settings, name: str) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        removed = sqlite.remove_saved_search(conn, name)
        conn.commit()
    finally:
        conn.close()
    return {"removed": removed}


# ----------------------------------------------------------------- jobs
_JOBS: dict[str, dict] = {}
_JOBS_LOCK = threading.Lock()
_JOBS_KEEP = 20


def _job_update(job_id: str, **fields) -> None:
    with _JOBS_LOCK:
        if job_id in _JOBS:
            _JOBS[job_id].update(fields)


def _run_reindex(cfg: Settings, job_id: str) -> None:
    try:
        conn = sqlite.connect(cfg.db_path)
        try:
            counters = ingest(conn, cfg)
        finally:
            conn.close()
        _job_update(job_id, status="done", counters=counters, finished=_now())
    except Exception as exc:  # noqa: BLE001 - the job reports, it does not crash
        log.warning("reindex job failed: %s", exc)
        _job_update(job_id, status="failed", error=str(exc), finished=_now())


def start_reindex(cfg: Settings) -> dict:
    job_id = uuid.uuid4().hex[:12]
    with _JOBS_LOCK:
        _JOBS[job_id] = {
            "id": job_id,
            "kind": "reindex",
            "status": "running",
            "started": _now(),
            "counters": None,
        }
        if len(_JOBS) > _JOBS_KEEP:
            for stale in sorted(_JOBS)[: len(_JOBS) - _JOBS_KEEP]:
                _JOBS.pop(stale, None)

    threading.Thread(
        target=_run_reindex, args=(cfg, job_id), name=f"reindex-{job_id}", daemon=True
    ).start()
    return _JOBS[job_id]


def job(job_id: str) -> dict | None:
    with _JOBS_LOCK:
        found = _JOBS.get(job_id)
        return dict(found) if found else None


# ------------------------------------------------------------ streaming
def answer_stream(
    conn,
    cfg: Settings,
    question: str,
    k: int = 6,
    history: list[dict] | None = None,
):
    """Yield NDJSON-ready events: sources, deltas, then done or error."""
    hits = _search(conn, cfg, question, k=k)

    try:
        sqlite.log_query(conn, _now(), question, "answer", len(hits))
        conn.commit()
    except Exception as exc:  # noqa: BLE001
        log.warning("could not log the question: %s", exc)

    yield {
        "type": "sources",
        "sources": [
            {
                "n": index,
                "path": hit["path"],
                "heading": hit["heading"],
                "start": hit["start"],
                "end": hit["end"],
            }
            for index, hit in enumerate(hits, start=1)
        ],
    }

    if not hits:
        yield {"type": "delta", "text": core_answer.NO_ANSWER}
        yield {"type": "done"}
        return

    prompt = core_answer.build_prompt(
        question, hits, core_answer.new_nonce(), history
    )
    try:
        for delta in llm.chat_stream(core_answer.SYSTEM, prompt, cfg):
            yield {"type": "delta", "text": delta}
    except Exception as exc:  # noqa: BLE001 - report, do not break the stream
        yield {"type": "error", "error": str(exc)}
        return

    yield {"type": "done"}


# ------------------------------------------------------------ feedback
def record_feedback(conn, question: str, useful: bool, sources: list) -> None:
    sqlite.add_feedback(
        conn, _now(), question, useful, json.dumps(sources, ensure_ascii=False)
    )
    conn.commit()


def feedback_questions(conn) -> list[dict]:
    """Useful answers become candidate real eval questions."""
    questions: list[dict] = []
    for row in sqlite.useful_questions(conn):
        sources = json.loads(row["sources"]) or []
        if not sources:
            continue
        questions.append(
            {"q": row["question"], "expect": str(sources[0].get("path", ""))}
        )
    return questions


# ------------------------------------------------------------ verifying
VERIFY_PROMPT = """You check whether an answer is supported by its sources.

List the sentences that are NOT supported by the sources, one per line,
copied exactly. If every sentence is supported, reply with the single word NONE.
Do not explain."""


def verify_answer(cfg: Settings, answer: str, hits: list[dict]) -> dict:
    sources = "\n\n".join(
        f"[{index}] {hit['text'][:800]}"
        for index, hit in enumerate(hits, start=1)
    )
    reply = llm.chat(
        VERIFY_PROMPT,
        f"Answer:\n{answer}\n\nSources:\n{sources}",
        cfg,
    )

    if reply.strip().upper().startswith("NONE"):
        return {"unsupported": []}

    lines = [line.strip(" -•\t") for line in reply.splitlines() if line.strip()]
    return {"unsupported": lines[:10]}


# ------------------------------------------------------------ extracting
EXTRACT_PROMPT = """Extract the requested fields from the passage.

Reply with JSON only, one object with exactly these keys: {keys}.
Each value must be a short quote from the passage, or "N/A" when absent."""


def _first_json(text: str) -> dict:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return {}
    try:
        value = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def extract_table(cfg: Settings, paths: list[str], columns: list[str]) -> dict:
    rows: list[dict] = []
    for path in paths:
        try:
            document = read_document(cfg.vault / path)
        except OSError:
            continue

        answer = llm.chat(
            EXTRACT_PROMPT.format(keys=", ".join(columns)),
            f"Passage:\n{document.text[:4000]}",
            cfg,
        )
        values = _first_json(answer)
        rows.append(
            {
                "path": path,
                "values": {
                    column: str(values.get(column, "N/A"))[:300] for column in columns
                },
            }
        )

    return {"columns": columns, "rows": rows}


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


# ---------------------------------------------------------------- tags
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


# ------------------------------------------------------------ timeline
def timeline(conn, cfg: Settings, tag: str | None = None) -> list[dict]:
    rows = conn.execute(
        """
        SELECT f.path, COALESCE(f.created, '') AS created, f.mtime
        FROM files f
        WHERE ? IS NULL OR EXISTS (
            SELECT 1 FROM tags t WHERE t.file_id = f.id AND t.tag = ?
        )
        ORDER BY COALESCE(f.created, '') DESC, f.path
        """,
        (tag, tag),
    ).fetchall()

    months: dict[str, list[dict]] = {}
    for row in rows:
        stamp = row["created"][:10] or datetime.fromtimestamp(
            row["mtime"], UTC
        ).date().isoformat()
        months.setdefault(stamp[:7], []).append(
            {"path": row["path"], "date": stamp}
        )

    return [
        {"month": month, "items": items}
        for month, items in sorted(months.items(), reverse=True)
    ]
