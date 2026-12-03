"""Retrieval metrics.

Pure functions over a ranked list of paths and the one path that is expected.
One relevant document per question keeps the maths honest: recall is binary,
MRR is a reciprocal rank, nDCG with binary relevance is 1/log2(rank + 2).
"""

from __future__ import annotations

import math
from collections.abc import Sequence


def first_rank(ranked: Sequence[str], expected: str) -> int | None:
    """Zero-based rank of the expected path, or None."""
    for index, path in enumerate(ranked):
        if path == expected:
            return index
    return None


def recall_at_k(ranked: Sequence[str], expected: str, k: int) -> float:
    rank = first_rank(ranked, expected)
    return 1.0 if rank is not None and rank < k else 0.0


def reciprocal_rank(ranked: Sequence[str], expected: str) -> float:
    rank = first_rank(ranked, expected)
    return 0.0 if rank is None else 1.0 / (rank + 1)


def ndcg_at_k(ranked: Sequence[str], expected: str, k: int) -> float:
    rank = first_rank(ranked, expected)
    if rank is None or rank >= k:
        return 0.0
    return 1.0 / math.log2(rank + 2)


def mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def summarize(
    ranked: Sequence[Sequence[str]], expected: Sequence[str], k: int
) -> dict[str, float]:
    """Mean recall@k, MRR and nDCG@k over a batch of questions."""
    if len(ranked) != len(expected):
        raise ValueError("ranked and expected must have the same length")
    return {
        f"recall@{k}": mean([recall_at_k(r, e, k) for r, e in zip(ranked, expected, strict=True)]),
        "mrr": mean([reciprocal_rank(r, e) for r, e in zip(ranked, expected, strict=True)]),
        f"ndcg@{k}": mean([ndcg_at_k(r, e, k) for r, e in zip(ranked, expected, strict=True)]),
    }
