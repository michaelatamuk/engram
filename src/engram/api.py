"""Use cases: the seam where core logic meets storage and providers.

Interfaces (CLI, web, MCP) call these functions and nothing else.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from .config import Settings
from .core import answer as core_answer
from .core import chunk as core_chunk
from .core import search as core_search
from .core.errors import IndexStale
from .parse import SUPPORTED, read_file
from .providers import embeddings, llm
from .store import sqlite, vectors

STARTER_NOTE = """# Welcome

This vault is empty. Write `.md` files here, then run:

```bash
engram ingest
engram find "something you wrote"
```
"""


class VectorCache:
    """All vectors in memory, invalidated by a cheap (db, count, top-id) stamp."""

    def __init__(self) -> None:
        self._stamp: tuple | None = None
        self.ids: list[int] = []
        self.matrix: list[list[float]] = []

    def load(self, conn, db_key: str) -> tuple[list[int], list[list[float]]]:
        stamp, rows = sqlite.all_vectors(conn)
        token = (db_key, stamp)
        if token != self._stamp:
            self.ids = [chunk_id for chunk_id, _ in rows]
            self.matrix = [vectors.unpack(blob) for _, blob in rows]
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


def ingest(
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

        rel = str(path.relative_to(vault)).replace("\\", "/")
        seen.add(rel)

        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        mtime = path.stat().st_mtime

        row = sqlite.find_file(conn, rel)
        if row and row["sha"] == sha and not full:
            counters["unchanged"] += 1
            continue

        pieces = core_chunk.split(read_file(path), cfg.chunk_size, cfg.chunk_overlap)
        file_id, created = sqlite.save_file(conn, rel, mtime, sha)

        if created:
            created_by_sha[sha] = rel
        else:
            sqlite.drop_chunks(conn, file_id)

        if not pieces:
            counters["emptied"] += 1
            continue

        counters["new" if created else "updated"] += 1

        encoded = embeddings.embed([piece.text for piece in pieces], cfg)
        for order, (piece, vector) in enumerate(zip(pieces, encoded, strict=True)):
            chunk_id = sqlite.add_chunk(conn, file_id, order, piece.heading, piece.text)
            sqlite.put_vector(conn, chunk_id, len(vector), vectors.pack(vector))
            counters["chunks"] += 1

    if reconcile:
        for row in sqlite.all_files(conn):
            if row["path"] in seen:
                continue
            sqlite.delete_file(conn, int(row["id"]))
            # Same bytes under a new name is a rename, not a deletion.
            key = "renamed" if row["sha"] in created_by_sha else "removed"
            counters[key] += 1

    conn.commit()
    return counters


def search(conn, cfg: Settings, query: str, k: int = 5, pool: int = 40) -> list[dict]:
    ids, matrix = _cache.load(conn, str(cfg.db_path))

    vector_rank: list[int] = []
    score_by_id: dict[int, float] = {}

    if matrix:
        query_vec = embeddings.embed([query], cfg)[0]
        scores = vectors.cosine(query_vec, matrix)
        order = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)[:pool]
        vector_rank = [ids[index] for index in order]
        score_by_id = {ids[index]: scores[index] for index in order}

    fts_rank = sqlite.fts_search(conn, core_search.fts_query(query), pool)

    fused = core_search.rrf_fuse([vector_rank, fts_rank])
    best = core_search.order(fused, pool)
    rows = {row["id"]: row for row in sqlite.load_hits(conn, best)}

    results: list[dict] = []
    for chunk_id in best:
        row = rows.get(chunk_id)
        if row is None:
            continue
        heading = row["heading"] or ""
        body = row["text"]
        if heading and body.startswith(heading):
            body = body[len(heading):].lstrip()
        results.append(
            {
                "id": chunk_id,
                "path": row["path"],
                "heading": heading,
                "text": row["text"],
                "cosine": round(score_by_id.get(chunk_id, 0.0), 4),
                "rrf": round(fused[chunk_id], 5),
                "snippet": " ".join(body.split())[:280],
            }
        )

    return results[:k]


def answer(conn, cfg: Settings, question: str, k: int = 6) -> dict:
    hits = search(conn, cfg, question, k=k)
    if not hits:
        return {"answer": core_answer.NO_ANSWER, "sources": []}

    text = llm.chat(core_answer.SYSTEM, core_answer.build_prompt(question, hits), cfg)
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
        }
    )
    return data
