"""Embedding backends and similarity.

Three backends, chosen with ENGRAM_EMBED:

  api    any OpenAI-compatible /v1/embeddings (Ollama, vLLM, OpenAI, ...)
  local  sentence-transformers, fully offline
  hash   signed hashing trick, no model, no network — for plumbing tests

All vectors are L2-normalised, so a dot product is a cosine.
"""

from __future__ import annotations

import hashlib
import math
import re
from functools import lru_cache

from . import config

_TOKEN = re.compile(r"\w+", re.UNICODE)


def normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _hash_embed(texts: list[str], dim: int) -> list[list[float]]:
    out: list[list[float]] = []
    for text in texts:
        vec = [0.0] * dim
        for token in _TOKEN.findall(text.lower()):
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            h = int.from_bytes(digest, "little")
            vec[h % dim] += 1.0 if (h >> 63) else -1.0
        out.append(normalize(vec))
    return out


def _api_embed(texts: list[str], cfg: config.Settings) -> list[list[float]]:
    from openai import OpenAI

    client = OpenAI(base_url=cfg.embed_base_url, api_key=cfg.embed_api_key)
    response = client.embeddings.create(model=cfg.embed_model, input=texts)
    return [normalize(item.embedding) for item in response.data]


@lru_cache(maxsize=2)
def _sentence_model(name: str):
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(name)


def _local_embed(texts: list[str], cfg: config.Settings) -> list[list[float]]:
    model = _sentence_model(cfg.embed_model)
    matrix = model.encode(texts, normalize_embeddings=True, batch_size=16)
    return [row.tolist() for row in matrix]


def embed(texts: list[str], cfg: config.Settings | None = None) -> list[list[float]]:
    cfg = cfg or config.load()
    if not texts:
        return []

    if cfg.embed_backend == "hash":
        return _hash_embed(texts, cfg.embed_dim)
    if cfg.embed_backend == "api":
        return _api_embed(texts, cfg)
    if cfg.embed_backend == "local":
        return _local_embed(texts, cfg)
    raise ValueError(
        f"unknown ENGRAM_EMBED backend {cfg.embed_backend!r}; use hash, api or local"
    )


def cosine(query: list[float], matrix: list[list[float]]) -> list[float]:
    """Cosine of `query` against every row. Rows are already normalised."""
    if not matrix:
        return []
    if len(matrix[0]) != len(query):
        raise ValueError(
            "embedding size mismatch: the index was built with another model. "
            "Run `engram ingest --reset`."
        )

    try:
        import numpy as np
    except ImportError:
        return [sum(a * b for a, b in zip(query, row)) for row in matrix]

    q = np.asarray(query, dtype="float32")
    m = np.asarray(matrix, dtype="float32")
    return (m @ q).tolist()
