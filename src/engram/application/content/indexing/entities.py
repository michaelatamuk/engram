"""Entity extraction, mention records and salience."""

from __future__ import annotations

import json
from datetime import date

from ....config import Settings
from ....config import aliases as alias_map
from ....core import entities as core_entities
from ....log import get
from ....providers import llm
from ....store.sqlite import memory as memory_store
from ...clock import now

log = get("application.index")


ENTITY_PROMPT = """List the named entities in the passage: people, teams, projects,
products and systems. One per line, lowercase, no numbering, no commentary.
Skip generic words and sentence starts."""


def entity_names(cfg: Settings, document) -> list[str]:
    if cfg.entities == "llm" and cfg.memory:
        try:
            answer = llm.chat(
                ENTITY_PROMPT, document.text[:4000], cfg, purpose="entities"
            )
            names = [
                line.strip(" -•\t.").lower()
                for line in answer.splitlines()
                if line.strip()
            ]
            names = [name for name in names if 2 < len(name) < 60][:12]
            if names:
                return sorted(set(names))
        except Exception as exc:  # noqa: BLE001 - fall back to the rules
            log.warning("entity extraction failed (%s), using rules", exc)

    return core_entities.extract(
        document.text, document.tags, alias_map.load(cfg.aliases)
    )


def refresh_salience(conn, entity_id: int) -> None:
    rows = conn.execute(
        "SELECT created FROM mentions WHERE entity_id = ?", (entity_id,)
    ).fetchall()
    dates = sorted(str(row[0])[:10] for row in rows if row[0])

    recency = 1.0
    if dates:
        try:
            days = (date.today() - date.fromisoformat(dates[-1])).days
        except ValueError:
            days = 0
        recency = 0.5 ** (max(days, 0) / 90)

    pinned = memory_store.entity_pinned(conn, entity_id)
    value = recency * len(rows) * (2.0 if pinned else 1.0)
    memory_store.set_salience(conn, entity_id, round(value, 4))


def record_entities(conn, cfg: Settings, rel: str, document) -> int:
    if not cfg.memory:
        return 0

    names = entity_names(cfg, document)
    snippet = " ".join(document.text.split())[:200]
    created = (document.created or now())[:10]

    entries: list[tuple[int, str, str | None]] = []
    for name in names:
        entity_id = memory_store.upsert_entity(conn, name, name)
        entries.append((entity_id, snippet, created))

    memory_store.replace_mentions(conn, rel, entries)
    for entity_id, _, _ in entries:
        refresh_salience(conn, entity_id)
    return len(entries)


def record_event(conn, kind: str, ref: str, payload: dict | None = None) -> None:
    memory_store.add_event(conn, now(), kind, ref, json.dumps(payload or {}))
