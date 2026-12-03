"""Embedding-model identity checks and score floors."""

from __future__ import annotations

from ....config import Settings
from ....core.errors import IndexStale
from ....store.sqlite import meta as meta_store


def model_key(cfg: Settings) -> str:
    return f"{cfg.embed_backend}:{cfg.embed_model}:{cfg.embed_dim}"


_CHECKED: set[tuple[str, str]] = set()


def ensure_model(conn, cfg: Settings) -> None:
    """Search must not silently compare vectors from two different models."""
    key = (str(cfg.db_path), model_key(cfg))
    if key in _CHECKED:
        return
    stored = meta_store.meta_get(conn, "embed_model")
    if stored is not None and stored != model_key(cfg):
        raise IndexStale(
            f"index was built with {stored!r}, config now says {model_key(cfg)!r}. "
            "Run `engram ingest --reset`."
        )
    _CHECKED.add(key)


def floor_score(cfg: Settings) -> float:
    """Minimum vector score when keyword search found nothing.

    The hash stub produces exactly zero for unrelated text, so a small floor
    removes noise there. Real embeddings have a high baseline similarity and
    get no floor unless one is configured.
    """
    if cfg.min_score is not None:
        return cfg.min_score
    return 0.05 if cfg.embed_backend == "hash" else 0.0


def check_model(conn, cfg: Settings) -> None:
    stored = meta_store.meta_get(conn, "embed_model")
    current = model_key(cfg)
    if stored is None:
        meta_store.meta_set(conn, "embed_model", current)
        return
    if stored != current:
        raise IndexStale(
            f"index was built with {stored!r}, config now says {current!r}. "
            "Run `engram ingest --reset`."
        )
