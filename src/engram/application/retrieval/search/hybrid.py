"""Hybrid vector and keyword search with reciprocal rank fusion."""

from __future__ import annotations

from ....config import Settings
from ....core import query as core_query
from ....core import simhash as core_simhash
from ....log import get
from ....providers import rerank as reranker
from ....store.sqlite import catalog as catalog_store
from ....store.sqlite import memory as memory_store
from ....store.sqlite.insights import queries as query_store
from ...clock import now
from ...content.indexing.models import ensure_model, floor_score
from .budget import start_model_query, take_model_call
from .stages import _candidates, _fuse, _shape, cache
from .variants import _search_variants

log = get("application.search")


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
        query_store.log_query(conn, now(), query, "search", len(results))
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
        allowed = catalog_store.file_ids_for(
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
    vector_rankings, fts_rankings, score_by_id, best_score = _candidates(
        conn, cfg, variants, pool, allowed, ids, matrix, file_of
    )

    # A query that matches nothing must return nothing, not the least-bad chunk.
    if not any(fts_rankings):
        if not score_by_id:
            return []
        if best_score < floor_score(cfg):
            return []

    fused, best, rows = _fuse(conn, vector_rankings, fts_rankings, pool)
    results = _shape(
        best, rows, fused, score_by_id, vector_rankings, fts_rankings, explain
    )

    # Near-identical passages are one result, not five.
    results = core_simhash.dedupe(results, distance=3)

    if cfg.salience and len(results) > 1:
        weights = memory_store.path_salience(conn)
        results.sort(
            key=lambda item: item["rrf"] + 0.002 * weights.get(item["path"], 0.0),
            reverse=True,
        )

    if cfg.rerank and len(results) > 1 and take_model_call():
        head = reranker.rerank(parsed.text, results[: cfg.rerank_top], cfg)
        results = head + results[cfg.rerank_top:]

    return results[:k]
