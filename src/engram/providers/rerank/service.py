"""Reranking dispatch: reorder the strongest candidates with a slower judge."""

from __future__ import annotations

from ...config import Settings
from ...log import get
from . import backends

log = get("providers.rerank")


def rerank(query: str, hits: list[dict], cfg: Settings) -> list[dict]:
    if not cfg.rerank or cfg.rerank_backend == "off" or len(hits) < 2:
        return hits

    try:
        if cfg.rerank_backend == "fake":
            return backends.fake(query, hits)
        if cfg.rerank_backend == "cross-encoder":
            return backends.cross_encoder(query, hits, cfg)
        if cfg.rerank_backend == "llm":
            return backends.llm(query, hits, cfg)
    except Exception as exc:  # noqa: BLE001 - reranking must never break search
        log.warning("rerank failed (%s), keeping fused order", exc)

    return hits
