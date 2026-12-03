"""Embedding backends: api, local, hash.

Every vector is L2-normalised, so a dot product is a cosine.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence
from functools import lru_cache

from ..config import Settings

_TOKEN = re.compile(r"\w+", re.UNICODE)


def normalize(vec: Sequence[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _hash(texts: Sequence[str], dim: int) -> list[list[float]]:
    """Signed hashing trick: no model, no network, plumbing tests only."""
    out: list[list[float]] = []
    for text in texts:
        vec = [0.0] * dim
        for token in _TOKEN.findall(text.lower()):
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            value = int.from_bytes(digest, "little")
            vec[value % dim] += 1.0 if (value >> 63) else -1.0
        out.append(normalize(vec))
    return out


def _api(texts: Sequence[str], cfg: Settings) -> list[list[float]]:
    import time

    from openai import OpenAI

    from .llm import _record

    started = time.perf_counter()
    client = OpenAI(base_url=cfg.embed_base_url, api_key=cfg.embed_api_key)
    response = client.embeddings.create(model=cfg.embed_model, input=list(texts))
    usage = getattr(response, "usage", None)
    _record(
        cfg,
        "embedding",
        cfg.embed_model,
        "\n".join(texts),
        started,
        int(getattr(usage, "prompt_tokens", 0) or 0),
        0,
    )
    return [normalize(item.embedding) for item in response.data]


@lru_cache(maxsize=2)
def _sentence_model(name: str):
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(name)


def _local(texts: Sequence[str], cfg: Settings) -> list[list[float]]:
    import time

    from .llm import _record

    started = time.perf_counter()
    model = _sentence_model(cfg.embed_model)
    matrix = model.encode(list(texts), normalize_embeddings=True, batch_size=16)
    _record(cfg, "embedding", cfg.embed_model, "\n".join(texts), started)
    return [row.tolist() for row in matrix]


def embed(texts: Sequence[str], cfg: Settings) -> list[list[float]]:
    if not texts:
        return []

    if cfg.embed_backend == "hash":
        return _hash(texts, cfg.embed_dim)
    if cfg.embed_backend == "api":
        return _api(texts, cfg)
    if cfg.embed_backend == "local":
        return _local(texts, cfg)
    raise RuntimeError(
        f"unknown ENGRAM_EMBED backend {cfg.embed_backend!r}; use hash, api or local"
    )


def hash_embed(texts: Sequence[str], dim: int) -> list[list[float]]:
    """Deterministic offline embeddings, exposed for benchmarks and tests."""
    return _hash(texts, dim)
