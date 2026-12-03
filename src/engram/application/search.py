"""Hybrid search and the model-call budget that guards it.

Search fuses vector and keyword rankings with reciprocal rank fusion. The
budget is thread-local so concurrent requests do not share a model-call
counter.
"""

from __future__ import annotations

import threading
from typing import Any

from .. import aliases as alias_map
from ..config import Settings
from ..core import query as core_query
from ..core import simhash as core_simhash
from ..core.retrieval import ranking as core_ranking
from ..log import get
from ..parse import read_document
from ..providers import embeddings, llm
from ..providers import rerank as reranker
from ..store import sqlite, vectors
from .clock import now
from .index import ensure_model, floor_score

log = get("application.search")
_MODEL_STATE = threading.local()


def start_model_query(cfg: Settings) -> None:
    _MODEL_STATE.used = 0
    _MODEL_STATE.limit = cfg.model_calls_per_query


def take_model_call() -> bool:
    used = int(getattr(_MODEL_STATE, "used", 0))
    limit = int(getattr(_MODEL_STATE, "limit", 3))
    if used >= limit:
        return False
    _MODEL_STATE.used = used + 1
    return True


_start_model_query = start_model_query
_take_model_call = take_model_call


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


cache = VectorCache()
_cache = cache


def _search_variants(text: str, cfg: Settings) -> list[str]:
    """Rule-based by default; a model may propose variants when asked."""
    if cfg.rewrite == "off":
        return [text]

    mapping = alias_map.load(cfg.aliases)
    if cfg.rewrite == "llm" and take_model_call():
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
        sqlite.log_query(conn, now(), query, "search", len(results))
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
    ensure_model(conn, cfg)
    start_model_query(cfg)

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

    ids, matrix = cache.load(conn, str(cfg.db_path))
    file_of = cache.file_of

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
                    conn, core_query.fts_query(variant), fetch
                )
                if allowed is None or file_of.get(chunk_id) in allowed
            ][:pool]
        )

    # A query that matches nothing must return nothing, not the least-bad chunk.
    if not any(fts_rankings):
        if not score_by_id:
            return []
        if best_score < floor_score(cfg):
            return []

    fused = core_ranking.rrf_fuse(vector_rankings + fts_rankings)
    best = core_ranking.top_k(fused, pool)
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

    if cfg.rerank and len(results) > 1 and take_model_call():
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
