"""Saved searches: their definition, schedule and removal."""

from __future__ import annotations

from ...config import Settings
from ...core.errors import EngramError
from ...store import sqlite
from ...store.sqlite import insights as insight_store
from ..clock import now


def add_saved_search(
    cfg: Settings, name: str, query: str, frequency: str = "off"
) -> dict:
    if frequency not in {"off", "daily", "weekly"}:
        raise EngramError("frequency must be off, daily or weekly")
    conn = sqlite.connect(cfg.db_path)
    try:
        insight_store.add_saved_search(conn, name, query, now())
        insight_store.set_saved_frequency(conn, name, frequency)
        conn.commit()
    finally:
        conn.close()
    return {"name": name, "query": query, "frequency": frequency}


def saved_searches(cfg: Settings) -> list[dict]:
    conn = sqlite.connect(cfg.db_path)
    try:
        return [
            {
                "name": row["name"],
                "query": row["query"],
                "last_run": row["last_run"],
                "frequency": row["frequency"],
                "last_research": row["last_research"],
            }
            for row in insight_store.saved_searches(conn)
        ]
    finally:
        conn.close()


def remove_saved_search(cfg: Settings, name: str) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        removed = insight_store.remove_saved_search(conn, name)
        conn.commit()
    finally:
        conn.close()
    return {"removed": removed}
