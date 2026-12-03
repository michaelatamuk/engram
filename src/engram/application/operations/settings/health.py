"""Health summary and model-usage reporting."""

from __future__ import annotations

from datetime import UTC, datetime

from ....config import Settings
from ....config import registry as settings
from ....store.sqlite import memory as memory_store
from ....store.sqlite import meta as meta_store
from ....store.sqlite.insights import usage as usage_store


def health(conn, cfg: Settings) -> dict:
    counts = dict(meta_store.counts(conn))
    rows = conn.execute("SELECT MAX(mtime) AS latest FROM files").fetchone()
    latest = rows["latest"] if rows else None
    changed = (
        datetime.fromtimestamp(latest, UTC).isoformat(timespec="seconds")
        if latest
        else ""
    )
    events = memory_store.recent_events(conn, 1)
    last_event = dict(events[0]) if events else None
    local = any(
        host in cfg.llm_base_url
        for host in ("localhost", "127.0.0.1", "0.0.0.0", "::1")
    )
    return {
        "files": counts.get("files", 0),
        "passages": counts.get("chunks", 0),
        "last_changed": changed,
        "answer_model": cfg.llm_model,
        "answer_local": local,
        "last_event": last_event,
        "settings_file": str(settings.settings_file(cfg.home)),
        "sentence": (
            f"{counts.get('chunks', 0)} passages from "
            f"{counts.get('files', 0)} notes. Last change {changed or 'never'}. "
            f"Answers use a {'local' if local else 'remote'} model."
        ),
    }


def model_usage(conn, days: int = 30) -> dict:
    rows = usage_store.usage_by_day(conn, days)
    totals = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0}
    items: list[dict] = []
    for row in rows:
        item = dict(row)
        items.append(item)
        totals["calls"] += int(item["calls"] or 0)
        totals["prompt_tokens"] += int(item["prompt_tokens"] or 0)
        totals["completion_tokens"] += int(item["completion_tokens"] or 0)
    return {"items": items, "totals": totals, "days": days}
