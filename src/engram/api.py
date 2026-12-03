"""Use cases: the seam where core logic meets storage and providers.

Interfaces (CLI, web, MCP) call these functions and nothing else.
"""

from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
import sqlite3
import tempfile
import threading
import urllib.error
import urllib.request
import uuid
import zipfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import yaml

from . import aliases as alias_map
from . import config
from . import settings_registry as settings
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
_MODEL_STATE = threading.local()


def _start_model_query(cfg: Settings) -> None:
    _MODEL_STATE.used = 0
    _MODEL_STATE.limit = cfg.model_calls_per_query


def _take_model_call() -> bool:
    used = int(getattr(_MODEL_STATE, "used", 0))
    limit = int(getattr(_MODEL_STATE, "limit", 3))
    if used >= limit:
        return False
    _MODEL_STATE.used = used + 1
    return True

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
        sqlite.replace_properties(conn, rel, _property_rows(document.meta))
        reanchor_annotations(conn, rel, document.text)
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

        for annotation_row in sqlite.annotations_for(conn, rel):
            _index_annotation(
                conn,
                cfg,
                rel,
                int(annotation_row["id"]),
                annotation_row["quote"],
                annotation_row["comment"],
            )

    if reconcile:
        for row in sqlite.all_files(conn):
            if row["path"] in seen:
                continue
            sqlite.delete_file(conn, int(row["id"]))
            sqlite.orphan_annotations(conn, row["path"])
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
    if cfg.rewrite == "llm" and _take_model_call():
        try:
            answer = llm.chat(
                "Turn the question into up to three short search queries. "
                "One per line, no numbering, no commentary.",
                text,
                cfg,
                purpose="rewrite",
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
    _start_model_query(cfg)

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

    if cfg.rerank and len(results) > 1 and _take_model_call():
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


def _answer_system(cfg: Settings) -> str:
    extra: list[str] = []
    if cfg.answer_length == "short":
        extra.append("Keep the answer under three sentences.")
    elif cfg.answer_length == "long":
        extra.append("Explain the reasoning in a few short paragraphs.")
    if cfg.answer_language != "auto":
        extra.append(f"Answer in {cfg.answer_language}.")
    return core_answer.SYSTEM + ("\n" + " ".join(extra) if extra else "")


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

    if not _take_model_call():
        return {
            "answer": (
                "This question used its model budget. Try a shorter question "
                "or raise Model calls per question in Settings."
            ),
            "sources": [],
        }

    text = llm.chat(
        _answer_system(cfg),
        core_answer.build_prompt(question, hits, core_answer.new_nonce(), history),
        cfg,
        purpose="answer",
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
    paths = {row["path"] for row in sqlite.all_files(conn)}
    data.update(
        {
            "embedder": f"{cfg.embed_backend}:{cfg.embed_model}",
            "vault": str(cfg.vault),
            "index": str(cfg.db_path),
            "vault_name": cfg.vault.name,
            "obsidian": (cfg.vault / ".obsidian").is_dir(),
            "graph": cfg.graph,
            "welcome_only": paths <= {"README.md"},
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
        _, body = frontmatter.split(content)
        reanchor_annotations(conn, rel, body)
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

    if kind == "research":
        return {"note": str(payload.get("note", "")), "kept": "review only"}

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
        purpose="contradiction",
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
    now = datetime.now(UTC)
    for row in sqlite.saved_searches(conn):
        hits = _search(conn, cfg, row["query"], k=3)
        last_run = row["last_run"]
        stale = True
        if last_run:
            try:
                stale = (now - datetime.fromisoformat(last_run)).days >= 7
            except ValueError:
                stale = True
        found.append(
            {
                "name": row["name"],
                "query": row["query"],
                "count": len(hits),
                "top": hits[0]["path"] if hits else None,
                "stale": stale,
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
    review_items: list[dict] = []
    for item in due_reviews(conn, now.isoformat(timespec="seconds"), 20):
        key = f"review:{item['id']}"
        if sqlite.digest_seen(conn, now.date().isoformat(), key):
            continue
        sqlite.mark_digest_seen(conn, now.date().isoformat(), key)
        review_items.append(item)

    saved_items: list[dict] = []
    for item in _saved_matches(conn, cfg):
        key = f"search:{item['name']}"
        if sqlite.digest_seen(conn, now.date().isoformat(), key):
            continue
        sqlite.mark_digest_seen(conn, now.date().isoformat(), key)
        saved_items.append(item)
    conn.commit()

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
        "saved": saved_items,
        "reviews": review_items,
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
            + (" · stale" if item.get("stale") else "")
            for item in data["saved"]
        ],
    )
    section(
        "Reviews due",
        [
            f"- “{item['quote']}” ({item['path']})"
            for item in data.get("reviews", [])
        ],
    )

    return "\n".join(lines).rstrip() + "\n"


def write_digest(cfg: Settings, data: dict) -> dict:
    return write_note(cfg, f"{DIGEST_DIR}{data['date']}.md", render_digest(data))


def add_saved_search(
    cfg: Settings, name: str, query: str, frequency: str = "off"
) -> dict:
    if frequency not in {"off", "daily", "weekly"}:
        raise EngramError("frequency must be off, daily or weekly")
    conn = sqlite.connect(cfg.db_path)
    try:
        sqlite.add_saved_search(conn, name, query, _now())
        sqlite.set_saved_frequency(conn, name, frequency)
        conn.commit()
    finally:
        conn.close()
    return {"name": name, "query": query, "frequency": frequency}


def saved_searches(cfg: Settings) -> list[dict]:
    conn = sqlite.connect(cfg.db_path)
    try:
        return [
            {
                "name": row["name"],
                "query": row["query"],
                "last_run": row["last_run"],
                "frequency": row["frequency"],
                "last_research": row["last_research"],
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
    if not _take_model_call():
        yield {
            "type": "error",
            "error": "This question used its model budget. Raise it in Settings.",
        }
        return
    try:
        for delta in llm.chat_stream(_answer_system(cfg), prompt, cfg):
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
        purpose="verify",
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
            purpose="extract",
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


# ----------------------------------------------------------------- graph
def graph(conn, cfg: Settings, limit: int = 1500) -> dict:
    """Notes and their links, resolved to paths and capped for the client."""
    if not cfg.graph:
        return {"disabled": True, "nodes": [], "edges": []}

    keys, paths = _link_index(conn)
    nodes = paths[:limit]
    known = set(nodes)

    edges: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for link in sqlite.all_links(conn):
        target = keys.get(link["dst"])
        if target is None or target not in known or link["src"] not in known:
            continue
        pair = (link["src"], target)
        if pair in seen:
            continue
        seen.add(pair)
        edges.append({"source": pair[0], "target": pair[1]})

    return {"disabled": False, "nodes": nodes, "edges": edges[:4000]}


# ---------------------------------------------------------- annotations
def reanchor_annotations(conn, rel: str, body: str) -> None:
    """Move highlight offsets after an edit; never delete an orphan."""
    for row in sqlite.annotations_for(conn, rel):
        quote = row["quote"]
        old = row["start_off"] or 0
        found = body.find(quote, max(0, old - 80))
        if found < 0:
            found = body.find(quote)
        if found >= 0:
            sqlite.update_annotation_anchor(
                conn, int(row["id"]), found, found + len(quote), False
            )
        else:
            sqlite.update_annotation_anchor(
                conn, int(row["id"]), None, None, True
            )


def _index_annotation(
    conn,
    cfg: Settings,
    rel: str,
    annotation_id: int,
    quote: str,
    comment: str = "",
) -> None:
    """Highlights are ordinary chunks, so search and citations see them."""
    row = sqlite.find_file(conn, rel)
    if row is None:
        return
    existing = sqlite.chunk_for_annotation(conn, annotation_id)
    if existing is not None:
        sqlite.delete_chunk(conn, int(existing["id"]))
    text = f"Highlight from {rel}: {quote.strip()}"
    if comment.strip():
        text += f"\n{comment.strip()}"
    vector = embeddings.embed([text], cfg)[0]
    chunk_id = sqlite.add_chunk(
        conn,
        int(row["id"]),
        100_000 + annotation_id,
        "Highlight",
        text,
        core_simhash.to_signed(core_simhash.simhash(text)),
        None,
        None,
        annotation_id=annotation_id,
    )
    sqlite.put_vector(conn, chunk_id, len(vector), vectors.pack(vector))


def annotate(
    cfg: Settings,
    rel: str,
    quote: str,
    comment: str = "",
    start_off: int | None = None,
    end_off: int | None = None,
    color: str = "amber",
    page: int | None = None,
    rects: list[dict] | None = None,
) -> dict:
    """Record a highlight. The note is not rewritten."""
    text = quote.strip()
    if not text:
        raise EngramError("select a passage first")

    target = resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"not found: {rel}")

    conn = sqlite.connect(cfg.db_path)
    try:
        annotation_id = sqlite.add_annotation(
            conn,
            rel,
            text[:2000],
            start_off,
            end_off,
            comment.strip()[:2000],
            _now(),
            color=color or "amber",
            page=page,
            rects=json.dumps(rects) if rects else None,
        )
        _index_annotation(conn, cfg, rel, annotation_id, text, comment)
        conn.commit()
    finally:
        conn.close()
    return {"id": annotation_id, "path": rel}


def list_annotations(conn, rel: str) -> list[dict]:
    return [
        {
            "id": row["id"],
            "path": row["path"],
            "quote": row["quote"],
            "comment": row["comment"],
            "start_off": row["start_off"],
            "end_off": row["end_off"],
            "created": row["created"],
            "color": row["color"],
            "orphaned": bool(row["orphaned"]),
            "page": row["page"],
            "rects": json.loads(row["rects"]) if row["rects"] else [],
        }
        for row in sqlite.annotations_for(conn, rel)
    ]


def remove_annotation(cfg: Settings, annotation_id: int) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        chunk = sqlite.chunk_for_annotation(conn, annotation_id)
        if chunk is not None:
            sqlite.delete_chunk(conn, int(chunk["id"]))
        removed = sqlite.delete_annotation(conn, annotation_id)
        conn.commit()
    finally:
        conn.close()
    if not removed:
        raise EngramError(f"no annotation {annotation_id}")
    return {"deleted": annotation_id}


# ------------------------------------------------------- link explorer
def _link_index(conn) -> tuple[dict[str, str], list[str]]:
    rows = sqlite.all_files(conn)
    keys: dict[str, str] = {}
    for row in rows:
        keys.setdefault(Path(row["path"]).stem.lower(), row["path"])
        keys.setdefault(core_links.normalise(row["path"]), row["path"])
    return keys, [row["path"] for row in rows]


def neighbourhood(
    conn, cfg: Settings, rel: str, depth: int = 2, limit: int = 200
) -> dict:
    """The note's links up to `depth` hops, capped for the explorer."""
    if not cfg.graph:
        return {"disabled": True, "center": rel, "nodes": [], "edges": []}

    keys, paths = _link_index(conn)
    if rel not in paths:
        raise EngramError(f"not found: {rel}")

    adjacency: dict[str, set[str]] = {}
    for link in sqlite.all_links(conn):
        target = keys.get(link["dst"])
        source = link["src"]
        if target is None or target == source:
            continue
        adjacency.setdefault(source, set()).add(target)
        adjacency.setdefault(target, set()).add(source)

    hops: dict[str, int] = {rel: 0}
    frontier = [rel]
    for step in range(1, max(depth, 0) + 1):
        following: list[str] = []
        for node in frontier:
            for neighbour in sorted(adjacency.get(node, ())):
                if neighbour in hops or len(hops) >= limit:
                    continue
                hops[neighbour] = step
                following.append(neighbour)
        frontier = following
        if not frontier or len(hops) >= limit:
            break

    nodes = [
        {"path": path, "depth": hops[path]}
        for path in sorted(hops, key=lambda item: (hops[item], item))
    ]
    edges = [
        {"source": source, "target": target}
        for source, targets in sorted(adjacency.items())
        if source in hops
        for target in sorted(targets)
        if target in hops and source < target
    ]
    return {"disabled": False, "center": rel, "nodes": nodes, "edges": edges}


# --------------------------------------------------------- bulk actions
_UNDO_LOCK = threading.Lock()
_UNDO: dict[str, list[dict]] = {}
_UNDO_ORDER: list[str] = []
_UNDO_LIMIT = 20


def _remember_undo(entries: list[dict]) -> str:
    token = uuid.uuid4().hex[:12]
    with _UNDO_LOCK:
        _UNDO[token] = entries
        _UNDO_ORDER.append(token)
        while len(_UNDO_ORDER) > _UNDO_LIMIT:
            _UNDO.pop(_UNDO_ORDER.pop(0), None)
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

    return {"changed": len(entries), "undo": _remember_undo(entries)}


def undo_bulk(cfg: Settings, token: str) -> dict:
    with _UNDO_LOCK:
        entries = _UNDO.pop(token, None)
        if token in _UNDO_ORDER:
            _UNDO_ORDER.remove(token)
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


# ---------------------------------------------------- typed properties
PROPERTY_TYPES = (
    "text",
    "number",
    "date",
    "select",
    "multi-select",
    "checkbox",
    "url",
    "person",
)
RESERVED_META = {"tags", "tag", "created", "date"}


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


def _flat_values(value: Any) -> list[str]:
    if isinstance(value, bool):
        return ["true" if value else "false"]
    if isinstance(value, (int, float)):
        return [str(value)]
    if isinstance(value, date) and not isinstance(value, datetime):
        return [value.isoformat()]
    if isinstance(value, list):
        out: list[str] = []
        for item in value:
            out.extend(_flat_values(item))
        return out
    if value is None:
        return []
    text = str(value).strip()
    return [text] if text else []


def _property_rows(meta: dict) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    for name, value in meta.items():
        if str(name).lower() in RESERVED_META:
            continue
        for flat in _flat_values(value):
            rows.append((str(name), flat[:1000]))
    return rows


def coerce_property(value: Any, kind: str, options: list[str]) -> Any:
    """Convert a user edit to the property's type. None means remove it."""
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None

    if kind == "checkbox":
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in {"1", "true", "yes", "on", "✓"}

    if kind == "number":
        try:
            number = float(str(value).replace(",", "."))
        except ValueError:
            raise EngramError(f"not a number: {value!r}") from None
        return int(number) if number.is_integer() else number

    if kind == "date":
        text = str(value).strip()[:10]
        try:
            return date.fromisoformat(text).isoformat()
        except ValueError:
            raise EngramError(f"not a date (use YYYY-MM-DD): {value!r}") from None

    if kind == "multi-select":
        raw = value if isinstance(value, list) else str(value).split(",")
        items = [str(item).strip() for item in raw if str(item).strip()]
        if options:
            unknown = [item for item in items if item not in options]
            if unknown:
                raise EngramError(
                    f"unknown option(s) for this property: {', '.join(unknown)}"
                )
        return items

    text = str(value).strip()
    if kind == "select" and options and text not in options:
        raise EngramError(f"unknown option: {text!r}")
    return text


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
        values = sqlite.all_properties(conn, prop["name"])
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


def set_property(cfg: Settings, rel: str, name: str, value: Any) -> dict:
    """Write one typed value into front matter through the single write path."""
    specs = {item["name"]: item for item in property_schema(cfg)}
    spec = specs.get(name, {"type": "text", "options": []})

    target = resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"not found: {rel}")

    meta, body = frontmatter.split(
        target.read_text(encoding="utf-8", errors="replace")
    )
    converted = coerce_property(value, spec["type"], spec.get("options") or [])
    if converted is None:
        meta.pop(name, None)
    else:
        meta[name] = converted

    front = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False).rstrip()
    write_note(cfg, rel, f"---\n{front}\n---\n{body}")
    return {"path": rel, "name": name, "value": converted}


def properties_of(conn, cfg: Settings, rel: str) -> dict:
    """Schema definitions that apply to this note plus the note's values."""
    specs = [
        item
        for item in property_schema(cfg)
        if not item["scope"] or rel.startswith(item["scope"] + "/")
    ]
    values: dict[str, list[str]] = {}
    for row in sqlite.properties_for(conn, rel):
        values.setdefault(row["name"], []).append(row["value"])

    return {
        "schema": specs,
        "values": {
            name: value if len(value) > 1 else value[0]
            for name, value in values.items()
        },
    }


def note_list(
    conn,
    cfg: Settings,
    filters: dict[str, str] | None = None,
    sort: str = "path",
) -> dict:
    """Every note with its typed values, filtered and sorted by properties."""
    required = sorted((filters or {}).items())
    rows = sqlite.note_list(conn, required, sort)

    values: dict[str, dict[str, Any]] = {}
    for row in sqlite.property_values(conn):
        bucket = values.setdefault(row["path"], {})
        current = bucket.get(row["name"])
        if current is None:
            bucket[row["name"]] = row["value"]
        elif isinstance(current, list):
            current.append(row["value"])
        else:
            bucket[row["name"]] = [current, row["value"]]

    return {
        "notes": [
            {
                "path": row["path"],
                "created": row["created"] or "",
                "modified": datetime.fromtimestamp(
                    row["mtime"], UTC
                ).isoformat(timespec="seconds"),
                "values": values.get(row["path"], {}),
            }
            for row in rows
        ],
        "schema": property_schema(cfg),
    }


def parse_property_filters(raw: str) -> dict[str, str]:
    """`status=active priority=high` -> dict. Unknown tokens are ignored."""
    filters: dict[str, str] = {}
    for token in raw.split():
        name, separator, value = token.partition("=")
        if separator and name.strip() and value.strip():
            filters[name.strip()] = value.strip()
    return filters


# ------------------------------------------------------------- uploads
ATTACHMENT_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".pdf",
    ".mp3",
    ".m4a",
    ".wav",
    ".webm",
    ".ogg",
    ".zip",
}
NOTE_SUFFIXES = {".md", ".markdown", ".txt"}
NOTE_UPLOAD_LIMIT = 10 * 1024 * 1024
ATTACHMENT_LIMIT = 25 * 1024 * 1024


def safe_filename(name: str) -> str:
    """A file name that cannot escape its folder or upset Windows."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", Path(name).name).strip(".-")
    cleaned = cleaned[:80]
    return cleaned or "upload"


def _unique_note_path(cfg: Settings, name: str) -> str:
    stem = Path(name).stem or "capture"
    slug = _slug(stem)[:60] or "capture"
    stamp = datetime.now(UTC).astimezone().date().isoformat()
    base = f"inbox/{stamp}-{slug}"
    candidate = f"{base}.md"
    counter = 2
    while (cfg.vault / candidate).exists():
        candidate = f"{base}-{counter}.md"
        counter += 1
    return candidate


def upload_note(cfg: Settings, filename: str, data: bytes) -> dict:
    """A dropped markdown/text file becomes an indexed inbox note."""
    if len(data) > NOTE_UPLOAD_LIMIT:
        raise EngramError("the note is larger than 10 MB")
    name = safe_filename(filename)
    if Path(name).suffix.lower() not in NOTE_SUFFIXES:
        raise EngramError(f"cannot capture {name} as a note")

    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("utf-8", errors="replace")

    rel = _unique_note_path(cfg, name)
    if frontmatter.split(text)[0]:
        content = text
    else:
        content = _front_matter(
            datetime.now(UTC).astimezone().isoformat(timespec="seconds"),
            f"upload:{name}",
            (),
        )
        if not text.lstrip().startswith("#"):
            content += f"# {Path(name).stem}\n\n"
        content += text.strip() + "\n"

    write_note(cfg, rel, content)
    return {"path": rel, "kind": "note"}


def save_attachment(cfg: Settings, filename: str, data: bytes) -> dict:
    """Images and files go to vault/attachments/, deduplicated by content."""
    if len(data) > ATTACHMENT_LIMIT:
        raise EngramError("the file is larger than 25 MB")
    name = safe_filename(filename)
    suffix = Path(name).suffix.lower()
    if suffix not in ATTACHMENT_SUFFIXES:
        raise EngramError(f"file type not allowed: {suffix or 'none'}")

    digest = hashlib.sha256(data).hexdigest()
    folder = cfg.vault / "attachments"
    folder.mkdir(parents=True, exist_ok=True)

    for existing in folder.glob(f"{digest[:8]}-*"):
        return {
            "path": "attachments/" + existing.name,
            "kind": "attachment",
            "duplicate": True,
        }

    target_name = f"{digest[:8]}-{name}"
    (folder / target_name).write_bytes(data)
    return {
        "path": "attachments/" + target_name,
        "kind": "attachment",
        "duplicate": False,
    }


def attachment_file(cfg: Settings, rel: str) -> Path:
    """Resolve an attachment path; anything outside attachments/ is rejected."""
    folder = (cfg.vault / "attachments").resolve()
    target = (cfg.vault / rel).resolve()
    if target != folder and folder not in target.parents:
        raise EngramError("not an attachment")
    if not target.is_file():
        raise EngramError(f"not found: {rel}")
    return target


# --------------------------------------------------------- url capture
def capture_url(cfg: Settings, url: str, tags: tuple[str, ...] = ()) -> dict:
    """Fetch a page (SSRF-guarded) and capture its readable text."""
    title, text = url_reader.fetch(url)
    return add_capture(cfg, text, source=url, tags=tags, title=title)


# ---------------------------------------------------------- settings
def settings_described(cfg: Settings, reveal: bool = False) -> dict:
    items = settings.describe(cfg.home, reveal=reveal)
    return {
        "settings": items,
        "groups": list(settings.GROUPS),
        "file": str(settings.settings_file(cfg.home)),
        "version": settings.SETTINGS_VERSION,
    }


def _settings_event(cfg: Settings, key: str, change: dict, surface: str) -> None:
    before = change.get("from")
    after = change.get("to")
    if isinstance(before, Path):
        before = str(before)
    if isinstance(after, Path):
        after = str(after)
    try:
        conn = sqlite.connect(cfg.db_path)
        try:
            sqlite.add_event(
                conn,
                _now(),
                "settings.changed",
                key,
                json.dumps(
                    {"from": before, "to": after, "surface": surface},
                    ensure_ascii=False,
                ),
            )
            conn.commit()
        finally:
            conn.close()
    except Exception as exc:  # noqa: BLE001 - auditing must not block a save
        log.warning("could not write the settings event: %s", exc)


def update_settings(
    cfg: Settings, updates: dict[str, Any], surface: str = "web"
) -> dict:
    result = settings.write(cfg.home, updates, surface=surface)
    for key, change in result["changes"].items():
        _settings_event(cfg, key, change, surface)
    return result


def reset_setting(cfg: Settings, key: str, surface: str = "web") -> dict:
    entry = settings.BY_KEY.get(key)
    if entry is None:
        raise EngramError(f"unknown setting: {key}")
    current = config.load(home=cfg.home)
    before = getattr(current, entry.field)
    result = settings.remove(cfg.home, key)
    _settings_event(cfg, key, {"from": before, "to": None}, surface)
    return result


def export_settings(cfg: Settings) -> dict:
    """A portable file with effective values; secrets stay out of the export."""
    current = config.load(home=cfg.home)
    values: dict[str, Any] = {}
    for entry in settings.SETTINGS:
        if entry.secret:
            continue
        value = getattr(current, entry.field)
        values[entry.key] = str(value) if isinstance(value, Path) else value
    return {"text": settings.dump(cfg.home, values), "file": "engram-settings.toml"}


def import_settings(cfg: Settings, text: str, surface: str = "web") -> dict:
    document = settings.parse_document(text)
    settings.backup(cfg.home)
    result = settings.write(cfg.home, document, surface=surface)
    for key, change in result["changes"].items():
        _settings_event(cfg, key, change, surface)
    return result


def reset_all_settings(cfg: Settings, surface: str = "web") -> dict:
    saved = settings.backup(cfg.home)
    path = settings.settings_file(cfg.home)
    if path.is_file():
        path.unlink()
    _settings_event(
        cfg, "*", {"from": "settings.toml", "to": "defaults"}, surface
    )
    return {"reset": True, "backup": str(saved) if saved else None}


def settings_impact(cfg: Settings, keys: list[str]) -> list[dict]:
    try:
        conn = sqlite.connect(cfg.db_path)
        try:
            counts = dict(sqlite.counts(conn))
        finally:
            conn.close()
    except Exception:  # noqa: BLE001 - an estimate is optional
        counts = {"files": 0, "chunks": 0}

    out: list[dict] = []
    for key in keys:
        entry = settings.BY_KEY.get(key)
        if entry is None or not entry.impact:
            continue
        message = entry.impact.format(
            passages=counts.get("chunks", 0), notes=counts.get("files", 0)
        )
        if "{passages}" in entry.impact:
            seconds = max(1, round(counts.get("chunks", 0) * 0.03))
            unit = "second" if seconds == 1 else "seconds"
            message = f"{message} About {seconds} {unit}."
        out.append({"key": key, "label": entry.label, "message": message})
    return out


def test_connection(cfg: Settings, service: str) -> dict:
    """A 3-second probe. Never returns or logs the key."""
    if service == "answers":
        base = cfg.llm_base_url
        key = cfg.llm_api_key
    elif service == "meaning":
        base = cfg.embed_base_url
        key = cfg.embed_api_key
    else:
        raise EngramError(f"unknown service: {service}")

    request = urllib.request.Request(
        base.rstrip("/") + "/models",
        headers={"Authorization": f"Bearer {key}"} if key else {},
    )
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            if 200 <= response.status < 300:
                return {"ok": True, "message": "The service answered."}
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            return {
                "ok": False,
                "message": "The service answered but refused the key.",
            }
        return {"ok": False, "message": f"The service answered with {exc.code}."}
    except Exception:  # noqa: BLE001 - the message is the product
        return {
            "ok": False,
            "message": f"Could not reach the service at {base}. Check the address.",
        }
    return {"ok": False, "message": "The service did not answer."}


def health(conn, cfg: Settings) -> dict:
    counts = dict(sqlite.counts(conn))
    rows = conn.execute("SELECT MAX(mtime) AS latest FROM files").fetchone()
    latest = rows["latest"] if rows else None
    changed = (
        datetime.fromtimestamp(latest, UTC).isoformat(timespec="seconds")
        if latest
        else ""
    )
    events = sqlite.recent_events(conn, 1)
    last_event = dict(events[0]) if events else None
    local = any(
        host in cfg.llm_base_url
        for host in ("localhost", "127.0.0.1", "0.0.0.0", "::1")
    )
    return {
        "files": counts.get("files", 0),
        "passages": counts.get("chunks", 0),
        "last_changed": changed,
        "answer_model": cfg.llm_model,
        "answer_local": local,
        "last_event": last_event,
        "settings_file": str(settings.settings_file(cfg.home)),
        "sentence": (
            f"{counts.get('chunks', 0)} passages from "
            f"{counts.get('files', 0)} notes. Last change {changed or 'never'}. "
            f"Answers use a {'local' if local else 'remote'} model."
        ),
    }


# --------------------------------------------------------------- ops
def _reachable(base: str, key: str, timeout: float = 2.0) -> bool:
    request = urllib.request.Request(
        base.rstrip("/") + "/models",
        headers={"Authorization": f"Bearer {key}"} if key else {},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return 200 <= response.status < 300
    except Exception:  # noqa: BLE001 - readiness is a yes/no
        return False


def readyz(conn, cfg: Settings) -> dict:
    checks: dict[str, bool] = {}
    checks["vault"] = cfg.vault.is_dir()
    checks["index"] = cfg.db_path.is_file()
    try:
        counts = dict(sqlite.counts(conn))
        checks["schema"] = True
    except Exception:  # noqa: BLE001
        counts = {"files": 0, "chunks": 0}
        checks["schema"] = False

    if cfg.embed_backend in {"api", "local"}:
        checks["model"] = _reachable(cfg.embed_base_url, cfg.embed_api_key)
    else:
        checks["model"] = True

    return {
        "ready": all(checks.values()),
        "checks": checks,
        "files": counts.get("files", 0),
        "passages": counts.get("chunks", 0),
    }


def model_usage(conn, days: int = 30) -> dict:
    rows = sqlite.usage_by_day(conn, days)
    totals = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0}
    items: list[dict] = []
    for row in rows:
        item = dict(row)
        items.append(item)
        totals["calls"] += int(item["calls"] or 0)
        totals["prompt_tokens"] += int(item["prompt_tokens"] or 0)
        totals["completion_tokens"] += int(item["completion_tokens"] or 0)
    return {"items": items, "totals": totals, "days": days}


# ------------------------------------------------------- backup / export
BACKUP_VERSION = 1


def backup(cfg: Settings, target: Path, with_index: bool = False) -> dict:
    """A zip of the vault plus a SHA-256 manifest. The index is optional."""
    target = target.expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    vault = cfg.vault.resolve()
    files: dict[str, str] = {}

    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(vault.rglob("*")):
            if not path.is_file():
                continue
            parts = path.relative_to(vault).parts
            if any(part in {".engram-trash", ".git"} for part in parts):
                continue
            rel = str(path.relative_to(vault)).replace("\\", "/")
            data = path.read_bytes()
            files[rel] = hashlib.sha256(data).hexdigest()
            archive.writestr(f"vault/{rel}", data)

        if with_index and cfg.db_path.is_file():
            conn = sqlite.connect(cfg.db_path)
            try:
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                temp = cfg.db_path.with_suffix(".backup.db")
                copy = sqlite3.connect(temp)
                conn.backup(copy)
                copy.close()
                archive.write(temp, "index/index.db")
                temp.unlink(missing_ok=True)
            finally:
                conn.close()

        manifest = {
            "version": BACKUP_VERSION,
            "created": _now(),
            "files": files,
            "index": bool(with_index),
        }
        archive.writestr(
            "manifest.json",
            json.dumps(manifest, ensure_ascii=False, indent=2),
        )

    return {"archive": str(target), "files": len(files), "index": with_index}


def restore(cfg: Settings, source: Path, force: bool = False) -> dict:
    """Verify the manifest, then write the vault and rebuild the index."""
    source = source.expanduser().resolve()
    if not source.is_file():
        raise EngramError(f"no backup at {source}")

    with zipfile.ZipFile(source) as archive:
        try:
            manifest = json.loads(archive.read("manifest.json"))
        except (KeyError, json.JSONDecodeError) as exc:
            raise EngramError("this file has no readable manifest") from exc
        if int(manifest.get("version", 0)) > BACKUP_VERSION:
            raise EngramError("this backup was written by a newer engram")
        files = manifest.get("files") or {}

        for rel, expected in files.items():
            try:
                data = archive.read(f"vault/{rel}")
            except KeyError as exc:
                raise EngramError(f"the backup is missing {rel}") from exc
            if hashlib.sha256(data).hexdigest() != expected:
                raise EngramError(f"{rel} does not match its checksum")

        existing = [
            path
            for path in cfg.vault.rglob("*")
            if path.is_file()
            and path.relative_to(cfg.vault).as_posix() != "README.md"
        ]
        if existing and not force:
            raise EngramError(
                "the vault is not empty; pass force to replace it"
            )

        for rel in files:
            target = resolve_note(cfg, rel)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(f"vault/{rel}"))

    conn = sqlite.connect(cfg.db_path)
    try:
        ingest(conn, cfg, full=True)
        counts = dict(sqlite.counts(conn))
    finally:
        conn.close()
    return {"restored": len(files), **counts}


def export_note(cfg: Settings, rel: str, as_html: bool = False) -> dict:
    target = resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"not found: {rel}")
    text = target.read_text(encoding="utf-8", errors="replace")
    if not as_html:
        return {"text": text, "filename": Path(rel).name, "media": "text/markdown"}
    meta, body = frontmatter.split(text)
    title = str(meta.get("title") or Path(rel).stem)
    paragraphs = [
        f"<p>{html_lib.escape(part.strip()).replace(chr(10), '<br>')}</p>"
        for part in re.split(r"\n\s*\n", body)
        if part.strip()
    ]
    html = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{html_lib.escape(title)}</title></head><body>"
        f"<h1>{html_lib.escape(title)}</h1>"
        + "".join(paragraphs)
        + "</body></html>"
    )
    return {
        "text": html,
        "filename": Path(rel).with_suffix(".html").name,
        "media": "text/html",
    }


def export_digest(cfg: Settings) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        data = digest(conn, cfg)
    finally:
        conn.close()
    text = render_digest(data)
    return {
        "text": text,
        "filename": f"engram-digest-{data['date']}.md",
        "media": "text/markdown",
    }


def export_vault_bytes(cfg: Settings) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "vault.zip"
        backup(cfg, target)
        return {
            "data": target.read_bytes(),
            "filename": f"engram-vault-{datetime.now(UTC).date().isoformat()}.zip",
            "media": "application/zip",
        }


# --------------------------------------------------------------- reading
READING_DIR = "reading/"


def save_reading(cfg: Settings, url: str, author: str = "") -> dict:
    """Fetch a page once, keep the readable text in a saved item."""
    title, text = url_reader.fetch(url)
    stamp = datetime.now(UTC).astimezone()
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:8]
    slug = _slug(title or "reading")[:60]
    rel = f"{READING_DIR}{stamp.date().isoformat()}-{slug}-{digest}.md"
    if (cfg.vault / rel).exists():
        return {"path": rel, "duplicate": True}

    front = {
        "url": url,
        "title": title or "Reading",
        "author": author,
        "saved": stamp.isoformat(timespec="seconds"),
        "status": "unread",
        "tags": ["reading"],
    }
    body = f"{text.strip()}\n"
    content = "---\n" + yaml.safe_dump(
        front, allow_unicode=True, sort_keys=False
    ).rstrip() + "\n---\n" + body
    return {**write_note(cfg, rel, content), "duplicate": False}


def reading_items(conn, cfg: Settings) -> list[dict]:
    folder = cfg.vault / READING_DIR.rstrip("/")
    items: list[dict] = []
    if not folder.is_dir():
        return items
    for path in sorted(folder.glob("*.md")):
        rel = str(path.relative_to(cfg.vault)).replace("\\", "/")
        meta, body = frontmatter.split(
            path.read_text(encoding="utf-8", errors="replace")
        )
        items.append(
            {
                "path": rel,
                "title": str(meta.get("title") or path.stem),
                "url": str(meta.get("url") or ""),
                "author": str(meta.get("author") or ""),
                "saved": str(meta.get("saved") or ""),
                "status": str(meta.get("status") or "unread"),
                "highlights": sqlite.annotation_count(conn, rel),
                "words": len(body.split()),
            }
        )
    return items


def set_reading_status(cfg: Settings, rel: str, status: str) -> dict:
    if status not in {"unread", "reading", "done"}:
        raise EngramError("status must be unread, reading or done")
    return set_property(cfg, rel, "status", status)


def pdf_pages(cfg: Settings, rel: str) -> dict:
    target = resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"not found: {rel}")
    try:
        import fitz
    except ImportError:
        raise EngramError(
            "PDF reading needs pymupdf; install engram[parsers]"
        ) from None

    pages: list[dict] = []
    with fitz.open(target) as document:
        for index, page in enumerate(document, start=1):
            pages.append({"page": index, "text": page.get_text()})
    return {"path": rel, "pages": pages}


# ------------------------------------------------------------- highlights
def highlight_all(conn, query: str = "") -> list[dict]:
    rows = sqlite.all_annotations(conn)
    tags: dict[str, list[str]] = {}
    for row in conn.execute(
        "SELECT f.path, t.tag FROM tags t JOIN files f ON f.id = t.file_id"
    ):
        tags.setdefault(row["path"], []).append(row["tag"])

    found: list[dict] = []
    needle = query.strip().lower()
    for row in rows:
        haystack = f"{row['quote']} {row['comment']} {row['path']}".lower()
        if needle and needle not in haystack:
            continue
        found.append(
            {
                "id": row["id"],
                "path": row["path"],
                "quote": row["quote"],
                "comment": row["comment"],
                "created": row["created"],
                "color": row["color"],
                "orphaned": bool(row["orphaned"]),
                "page": row["page"],
                "rects": json.loads(row["rects"]) if row["rects"] else [],
                "tags": tags.get(row["path"], []),
            }
        )
    return found


def highlight_to_note(cfg: Settings, annotation_id: int) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        row = sqlite.annotation(conn, annotation_id)
    finally:
        conn.close()
    if row is None:
        raise EngramError(f"no highlight {annotation_id}")

    source = row["path"]
    title = Path(source).stem
    slug = _slug(row["quote"][:50]) or "highlight"
    rel = f"notes/highlight-{annotation_id}-{slug}.md"
    if (cfg.vault / rel).is_file():
        return {"path": rel, "duplicate": True}

    comment = row["comment"].strip()
    date = str(row["created"])[:10]
    body = (
        f"# Highlight from {title}\n\n"
        f"> {row['quote']}\n\n"
        + (f"{comment}\n\n" if comment else "")
        + f"Source: [[{Path(source).with_suffix('').as_posix()}]] · {date}\n"
    )
    content = (
        "---\n"
        + yaml.safe_dump(
            {"created": _now(), "source": source, "tags": ["highlight"]},
            allow_unicode=True,
            sort_keys=False,
        ).rstrip()
        + "\n---\n"
        + body
    )
    return {**write_note(cfg, rel, content), "duplicate": False}


def export_highlight(cfg: Settings, annotation_id: int) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        row = sqlite.annotation(conn, annotation_id)
    finally:
        conn.close()
    if row is None:
        raise EngramError(f"no highlight {annotation_id}")
    text = (
        f"> {row['quote']}\n\n"
        f"— [[{Path(row['path']).with_suffix('').as_posix()}]]"
        f", {str(row['created'])[:10]}\n"
    )
    if row["comment"]:
        text += f"\n{row['comment']}\n"
    return {"text": text, "filename": f"highlight-{annotation_id}.md"}


# ------------------------------------------------------------- reviews
REVIEW_INTERVALS = (1, 3, 7, 21, 60)


def add_review(cfg: Settings, annotation_id: int) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        if sqlite.annotation(conn, annotation_id) is None:
            raise EngramError(f"no highlight {annotation_id}")
        due = (datetime.now(UTC) + timedelta(days=1)).isoformat(
            timespec="seconds"
        )
        sqlite.add_review(conn, annotation_id, due, 1, _now())
        conn.commit()
    finally:
        conn.close()
    return {"annotation_id": annotation_id, "due": due, "interval": 1}


def due_reviews(conn, now: str | None = None, limit: int = 20) -> list[dict]:
    rows = sqlite.due_reviews(conn, now or _now(), min(max(limit, 1), 100))
    return [
        {
            "id": row["id"],
            "annotation_id": row["annotation_id"],
            "path": row["path"],
            "quote": row["quote"],
            "comment": row["comment"],
            "due": row["due"],
            "interval": row["interval"],
            "streak": row["streak"],
            "orphaned": bool(row["orphaned"]),
        }
        for row in rows
    ]


def answer_review(cfg: Settings, review_id: int, result: str) -> dict:
    if result not in {"remembered", "forgot", "later"}:
        raise EngramError("result must be remembered, forgot or later")
    conn = sqlite.connect(cfg.db_path)
    try:
        row = sqlite.review_by_id(conn, review_id)
        if row is None:
            raise EngramError(f"no review {review_id}")

        interval = int(row["interval"])
        streak = int(row["streak"])
        if result == "remembered":
            later = [value for value in REVIEW_INTERVALS if value > interval]
            interval = later[0] if later else REVIEW_INTERVALS[-1]
            streak += 1
        elif result == "forgot":
            interval = 1
            streak = 0
        due = (datetime.now(UTC) + timedelta(days=interval)).isoformat(
            timespec="seconds"
        )
        sqlite.update_review(conn, review_id, due, interval, streak, result)
        conn.commit()
    finally:
        conn.close()
    return {"id": review_id, "due": due, "interval": interval, "result": result}


# -------------------------------------------------------- readwise import
def _readwise_rows(path: Path) -> list[dict]:
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data.get("highlights", data) if isinstance(data, dict) else data
        return [row for row in rows if isinstance(row, dict)]

    import csv

    with path.open(encoding="utf-8", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def import_readwise(cfg: Settings, source: Path) -> dict:
    """Readwise CSV/JSON: source note when missing, dedupe by quote."""
    rows = _readwise_rows(source)
    conn = sqlite.connect(cfg.db_path)
    imported = 0
    skipped = 0
    try:
        existing = {
            (row["path"], row["quote"])
            for row in sqlite.all_annotations(conn)
        }
        notes: dict[str, str] = {}
        for row in rows:
            rel: str | None = None
            quote = str(
                row.get("Highlight") or row.get("quote") or row.get("text") or ""
            ).strip()
            if not quote:
                skipped += 1
                continue
            title = str(
                row.get("Title") or row.get("title") or "Readwise import"
            ).strip()
            url = str(row.get("URL") or row.get("url") or "").strip()
            author = str(row.get("Author") or row.get("author") or "").strip()
            comment = str(row.get("Note") or row.get("note") or "").strip()
            created = str(row.get("Date") or row.get("date") or _now())[:19]

            digest = hashlib.sha256(
                f"{title}|{url}".encode()
            ).hexdigest()[:8]
            slug = _slug(title)[:60]
            rel = notes.get(digest)
            target = cfg.vault / rel if rel else None
            if target is None or not target.is_file():
                rel = f"{READING_DIR}{datetime.now(UTC).date().isoformat()}-{slug}-{digest}.md"
                notes[digest] = rel
                front = {
                    "url": url,
                    "title": title,
                    "author": author,
                    "saved": _now(),
                    "status": "done",
                    "tags": ["reading", "readwise"],
                }
                content = (
                    "---\n"
                    + yaml.safe_dump(
                        front, allow_unicode=True, sort_keys=False
                    ).rstrip()
                    + "\n---\n"
                )
                write_note(cfg, rel, content)

            assert rel is not None
            path = cfg.vault / rel
            body = frontmatter.split(
                path.read_text(encoding="utf-8", errors="replace")
            )[1]
            if (rel, quote) in existing:
                skipped += 1
                continue

            start = body.find(quote)
            content = (
                path.read_text(encoding="utf-8", errors="replace").rstrip()
                + f"\n\n> {quote}\n"
            )
            write_note(cfg, rel, content)
            body = frontmatter.split(
                path.read_text(encoding="utf-8", errors="replace")
            )[1]
            start = body.find(quote)
            annotation_id = sqlite.add_annotation(
                conn,
                rel,
                quote,
                start if start >= 0 else None,
                start + len(quote) if start >= 0 else None,
                comment,
                created,
                color="amber",
            )
            _index_annotation(conn, cfg, rel, annotation_id, quote, comment)
            existing.add((rel, quote))
            imported += 1
        conn.commit()
    finally:
        conn.close()
    return {"imported": imported, "skipped": skipped, "rows": len(rows)}


# ------------------------------------------------------------ audio import
AUDIO_SUFFIXES = {".m4a", ".mp3", ".wav", ".webm", ".ogg", ".flac"}


def import_audio(
    cfg: Settings,
    source: Path,
    title: str | None = None,
    tags: tuple[str, ...] = (),
) -> dict:
    """Transcribe a recording and put the text in the inbox."""
    from .providers import llm

    if source.suffix.lower() not in AUDIO_SUFFIXES:
        raise EngramError(
            "audio must be m4a, mp3, wav, webm, ogg or flac"
        )
    data = source.read_bytes()
    if len(data) > ATTACHMENT_LIMIT:
        raise EngramError("the recording is larger than 25 MB")
    text = llm.transcribe(data, source.name, cfg)
    if not text:
        raise EngramError("the recording had no speech")
    return add_capture(
        cfg,
        text,
        source=f"audio:{source.name}",
        tags=tags,
        title=title or source.stem,
    )


RESEARCH_DIR = "notes/research/"


def run_research(
    cfg: Settings, name: str | None = None, force: bool = False
) -> list[dict]:
    """Run due saved searches and write one review note of genuinely new hits."""
    conn = sqlite.connect(cfg.db_path)
    written: list[dict] = []
    try:
        now = datetime.now(UTC)
        for row in sqlite.saved_searches(conn):
            if name and row["name"] != name:
                continue
            frequency = row["frequency"] or "off"
            if frequency == "off":
                continue
            if not force and row["last_research"]:
                try:
                    elapsed = now - datetime.fromisoformat(row["last_research"])
                except ValueError:
                    elapsed = timedelta(days=99)
                if elapsed.days < (1 if frequency == "daily" else 7):
                    continue

            hits = _search(conn, cfg, row["query"], k=12)
            seen = sqlite.research_seen(conn, row["query"])
            fresh = [
                hit
                for hit in hits
                if hit["path"] not in seen
                and not hit["path"].startswith((RESEARCH_DIR, "notes/digest/"))
            ]
            if not fresh:
                sqlite.touch_research(conn, int(row["id"]), _now())
                conn.commit()
                continue

            day = now.date().isoformat()
            slug = _slug(row["name"])[:40]
            rel = f"{RESEARCH_DIR}{day}-{slug}.md"
            lines = [
                f"# Research: {row['name']}",
                "",
                f"Query: `{row['query']}`",
                "",
                f"New on {day}:",
                "",
            ]
            for hit in fresh:
                stem = Path(hit["path"]).with_suffix("").as_posix()
                snippet = hit["text"].replace("\n", " ")[:160]
                lines.append(f"- [[{stem}]] — {snippet}")
                sqlite.mark_research_seen(conn, row["query"], hit["path"], _now())
            content = (
                "---\n"
                + yaml.safe_dump(
                    {
                        "created": _now(),
                        "query": row["query"],
                        "frequency": frequency,
                        "tags": ["research"],
                    },
                    allow_unicode=True,
                    sort_keys=False,
                ).rstrip()
                + "\n---\n"
                + "\n".join(lines)
                + "\n"
            )
            conn.commit()
            write_note(cfg, rel, content)
            sqlite.touch_research(conn, int(row["id"]), _now())
            _add(
                conn,
                "research",
                {
                    "name": row["name"],
                    "query": row["query"],
                    "note": rel,
                    "items": [hit["path"] for hit in fresh],
                },
                [hit["path"] for hit in fresh],
            )
            conn.commit()
            written.append({"name": row["name"], "path": rel, "items": len(fresh)})
    finally:
        conn.close()
    return written
