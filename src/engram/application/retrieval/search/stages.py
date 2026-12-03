"""Candidate retrieval, fusion and result shaping for hybrid search."""

from __future__ import annotations

from typing import Any

from ....config import Settings
from ....core import query as core_query
from ....core.retrieval import ranking as core_ranking
from ....providers import embeddings
from ....store import vectors
from ....store.sqlite import catalog as catalog_store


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
        stamp, rows = catalog_store.all_vectors(conn)
        token = (db_key, stamp)
        if token != self._stamp:
            self.ids = [chunk_id for chunk_id, _, _ in rows]
            self.file_of = {chunk_id: file_id for chunk_id, file_id, _ in rows}
            self.matrix = _as_matrix([vectors.unpack(blob) for _, _, blob in rows])
            self._stamp = token
        return self.ids, self.matrix


cache = VectorCache()
_cache = cache


def _candidates(
    conn,
    cfg: Settings,
    variants: list[str],
    pool: int,
    allowed: set[int] | None,
    ids: list[int],
    matrix: Any,
    file_of: dict[int, int],
) -> tuple[list[list[int]], list[list[int]], dict[int, float], float]:
    """Run every variant through vectors and BM25, applying filters first."""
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
                for chunk_id in catalog_store.fts_search(
                    conn, core_query.fts_query(variant), fetch
                )
                if allowed is None or file_of.get(chunk_id) in allowed
            ][:pool]
        )

    return vector_rankings, fts_rankings, score_by_id, best_score


def _fuse(
    conn,
    vector_rankings: list[list[int]],
    fts_rankings: list[list[int]],
    pool: int,
) -> tuple[dict[int, float], list[int], dict[int, Any]]:
    """Fuse the rankings with RRF and load the winning rows."""
    fused = core_ranking.rrf_fuse(vector_rankings + fts_rankings)
    best = core_ranking.top_k(fused, pool)
    rows = {row["id"]: row for row in catalog_store.load_hits(conn, best)}
    return fused, best, rows


def _shape(
    best: list[int],
    rows: dict[int, Any],
    fused: dict[int, float],
    score_by_id: dict[int, float],
    vector_rankings: list[list[int]],
    fts_rankings: list[list[int]],
    explain: bool,
) -> list[dict]:
    """Turn fused chunk ids into the public result dicts."""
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
    return results
