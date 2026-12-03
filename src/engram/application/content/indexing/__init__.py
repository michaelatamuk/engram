"""Indexing: vault setup, model checks, ingest, entities and highlights."""

from __future__ import annotations

from .entities import ENTITY_PROMPT, entity_names, record_entities, record_event, refresh_salience
from .highlights import index_highlight, reanchor_highlights
from .ingest import INGEST_LOCK, _ingest, index_file, ingest
from .models import _CHECKED, check_model, ensure_model, floor_score, model_key
from .vault import EXCLUDED_PARTS, STARTER_NOTE, ensure_vault

__all__ = [
    "ENTITY_PROMPT",
    "EXCLUDED_PARTS",
    "INGEST_LOCK",
    "STARTER_NOTE",
    "_CHECKED",
    "_ingest",
    "check_model",
    "ensure_model",
    "ensure_vault",
    "entity_names",
    "floor_score",
    "index_file",
    "index_highlight",
    "ingest",
    "model_key",
    "reanchor_highlights",
    "record_entities",
    "record_event",
    "refresh_salience",
]
