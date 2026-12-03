"""Entity memory: read the stored mentions, rebuild them, and evaluate."""

from __future__ import annotations

from pathlib import Path

import yaml

from ...config import Settings
from ...parse import Document, read_document
from ...store.sqlite import catalog as catalog_store
from ...store.sqlite import memory as memory_store
from ..content.indexing.entities import entity_names, record_entities


def memory(conn, cfg: Settings, name: str) -> dict | None:
    """Everything the base remembers about one entity, in time order."""
    key = name.strip().lower()
    row = memory_store.entity_row(conn, key)
    if row is None:
        return None

    mentions = memory_store.entity_mentions(conn, key)
    return {
        "name": row["display"],
        "salience": row["salience"],
        "pinned": bool(row["pinned"]),
        "mentions": [
            {
                "path": mention["path"],
                "created": mention["created"],
                "snippet": mention["snippet"],
            }
            for mention in mentions
        ],
    }


def entities(conn, cfg: Settings, limit: int = 50) -> list[dict]:
    return [
        {
            "name": row["display"],
            "kind": row["kind"],
            "salience": row["salience"],
            "pinned": bool(row["pinned"]),
        }
        for row in memory_store.all_entities(conn, limit)
    ]


def rebuild_entities(conn, cfg: Settings) -> dict[str, int]:
    """Re-extract every entity from the vault. Events are untouched."""
    memory_store.clear_memory(conn)
    entities_count = 0

    for row in catalog_store.all_files(conn):
        path = cfg.vault / row["path"]
        try:
            document = read_document(path)
        except OSError:
            continue
        entities_count += record_entities(conn, cfg, row["path"], document)

    conn.commit()
    return {
        "entities": len(memory_store.all_entities(conn, 10_000)),
        "mentions": entities_count,
    }


def evaluate_entities(cfg: Settings, path: Path) -> dict:
    """Precision and recall of entity extraction on a labelled YAML file."""
    cases = yaml.safe_load(path.read_text(encoding="utf-8")) or []

    hits = 0
    predicted_total = 0
    expected_total = 0

    for case in cases:
        document = Document(
            text=str(case.get("text", "")),
            tags=tuple(case.get("tags", ())),
        )
        predicted = set(entity_names(cfg, document))
        expected = {str(name).lower() for name in case.get("entities", [])}
        hits += len(predicted & expected)
        predicted_total += len(predicted)
        expected_total += len(expected)

    return {
        "precision": hits / predicted_total if predicted_total else 1.0,
        "recall": hits / expected_total if expected_total else 1.0,
        "cases": len(cases),
    }
