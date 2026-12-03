"""Search: model-call budget, query variants and hybrid ranking."""

from __future__ import annotations

from .budget import (
    _MODEL_STATE,
    _start_model_query,
    _take_model_call,
    start_model_query,
    take_model_call,
)
from .hybrid import _search, search
from .literal import matches
from .stages import VectorCache, _as_matrix, _cache, cache
from .variants import _search_variants

__all__ = [
    "VectorCache",
    "_MODEL_STATE",
    "_as_matrix",
    "_cache",
    "_search",
    "_search_variants",
    "_start_model_query",
    "_take_model_call",
    "cache",
    "matches",
    "search",
    "start_model_query",
    "take_model_call",
]
