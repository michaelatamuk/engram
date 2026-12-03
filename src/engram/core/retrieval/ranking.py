"""Rank fusion and ordering.

Pure functions. They receive ids and scores; fetching and query building are
the caller's job (see :mod:`engram.core.retrieval.query`).
"""

from __future__ import annotations

from collections.abc import Sequence


def rrf_fuse(rankings: Sequence[Sequence[int]], k: int = 60) -> dict[int, float]:
    """Reciprocal rank fusion: needs no score calibration across retrievers."""
    fused: dict[int, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking):
            fused[item] = fused.get(item, 0.0) + 1.0 / (k + rank + 1)
    return fused


def top_k(scores: dict[int, float], limit: int) -> list[int]:
    """The best ``limit`` ids, highest score first."""
    return sorted(scores, key=lambda chunk_id: scores[chunk_id], reverse=True)[:limit]
