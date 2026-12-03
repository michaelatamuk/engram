"""Embedding dispatch: the configured backend decides how text becomes vectors."""

from __future__ import annotations

from collections.abc import Sequence

from ...config import Settings
from .backends import api_embed, hash_embed, local_embed


def embed(texts: Sequence[str], cfg: Settings) -> list[list[float]]:
    if not texts:
        return []

    if cfg.embed_backend == "hash":
        return hash_embed(texts, cfg.embed_dim)
    if cfg.embed_backend == "api":
        return api_embed(texts, cfg)
    if cfg.embed_backend == "local":
        return local_embed(texts, cfg)
    raise RuntimeError(
        f"unknown ENGRAM_EMBED backend {cfg.embed_backend!r}; use hash, api or local"
    )
