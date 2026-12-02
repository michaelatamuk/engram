"""Ranking primitives: query building and rank fusion.

Pure functions. They receive ids and scores; fetching them is the caller's job.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

_WORD = re.compile(r"\w+", re.UNICODE)


def fts_query(query: str) -> str:
    """Every token as a quoted phrase, so FTS5 syntax can never throw."""
    tokens = _WORD.findall(query)
    if not tokens:
        return '""'
    return " OR ".join(f'"{token}"' for token in tokens)


def rrf_fuse(rankings: Sequence[Sequence[int]], k: int = 60) -> dict[int, float]:
    """Reciprocal rank fusion: needs no score calibration across retrievers."""
    fused: dict[int, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking):
            fused[item] = fused.get(item, 0.0) + 1.0 / (k + rank + 1)
    return fused


def order(scores: dict[int, float], limit: int) -> list[int]:
    return sorted(scores, key=lambda chunk_id: scores[chunk_id], reverse=True)[:limit]
