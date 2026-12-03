"""Saved searches and the research notes they produce."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import yaml

from ..config import Settings
from ..core.errors import EngramError
from ..core.text.slug import slugify
from ..store import sqlite
from .clock import now
from .notes.write import write_note
from .proposals import _add
from .search.hybrid import _search

RESEARCH_DIR = "notes/research/"


def add_saved_search(
    cfg: Settings, name: str, query: str, frequency: str = "off"
) -> dict:
    if frequency not in {"off", "daily", "weekly"}:
        raise EngramError("frequency must be off, daily or weekly")
    conn = sqlite.connect(cfg.db_path)
    try:
        sqlite.add_saved_search(conn, name, query, now())
        sqlite.set_saved_frequency(conn, name, frequency)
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
            for row in sqlite.saved_searches(conn)
        ]
    finally:
        conn.close()


def remove_saved_search(cfg: Settings, name: str) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        removed = sqlite.remove_saved_search(conn, name)
        conn.commit()
    finally:
        conn.close()
    return {"removed": removed}


def run_research(
    cfg: Settings, name: str | None = None, force: bool = False
) -> list[dict]:
    """Run due saved searches and write one review note of genuinely new hits."""
    conn = sqlite.connect(cfg.db_path)
    written: list[dict] = []
    try:
        current = datetime.now(UTC)
        for row in sqlite.saved_searches(conn):
            if name and row["name"] != name:
                continue
            frequency = row["frequency"] or "off"
            if frequency == "off":
                continue
            if not force and row["last_research"]:
                try:
                    elapsed = current - datetime.fromisoformat(row["last_research"])
                except ValueError:
                    elapsed = timedelta(days=99)
                if elapsed.days < (1 if frequency == "daily" else 7):
                    continue

            hits = _search(conn, cfg, row["query"], k=12)
            seen = sqlite.research_seen(conn, row["query"])
            fresh = [
                hit
                for hit in hits
                if hit["path"] not in seen
                and not hit["path"].startswith((RESEARCH_DIR, "notes/digest/"))
            ]
            if not fresh:
                sqlite.touch_research(conn, int(row["id"]), now())
                conn.commit()
                continue

            day = current.date().isoformat()
            slug = slugify(row["name"])[:40]
            rel = f"{RESEARCH_DIR}{day}-{slug}.md"
            lines = [
                f"# Research: {row['name']}",
                "",
                f"Query: `{row['query']}`",
                "",
                f"New on {day}:",
                "",
            ]
            for hit in fresh:
                stem = Path(hit["path"]).with_suffix("").as_posix()
                snippet = hit["text"].replace("\n", " ")[:160]
                lines.append(f"- [[{stem}]] — {snippet}")
                sqlite.mark_research_seen(conn, row["query"], hit["path"], now())
            content = (
                "---\n"
                + yaml.safe_dump(
                    {
                        "created": now(),
                        "query": row["query"],
                        "frequency": frequency,
                        "tags": ["research"],
                    },
                    allow_unicode=True,
                    sort_keys=False,
                ).rstrip()
                + "\n---\n"
                + "\n".join(lines)
                + "\n"
            )
            conn.commit()
            write_note(cfg, rel, content)
            sqlite.touch_research(conn, int(row["id"]), now())
            _add(
                conn,
                "research",
                {
                    "name": row["name"],
                    "query": row["query"],
                    "note": rel,
                    "items": [hit["path"] for hit in fresh],
                },
                [hit["path"] for hit in fresh],
            )
            conn.commit()
            written.append({"name": row["name"], "path": rel, "items": len(fresh)})
    finally:
        conn.close()
    return written
