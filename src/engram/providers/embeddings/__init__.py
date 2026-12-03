"""Embeddings: dispatch, backend implementations and the public helpers."""

from __future__ import annotations

from .backends import hash_embed, normalize
from .service import embed

__all__ = ["embed", "hash_embed", "normalize"]
