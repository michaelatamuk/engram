"""Run due saved searches and write one review note of genuinely new hits."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import yaml

from ...config import Settings
from ...core.text.slug import slugify
from ...store import sqlite
from ...store.sqlite.insights import saved as saved_store
from ..clock import now
from ..content.notes.write import write_note
from ..curation.proposals import _add
from ..retrieval.search.hybrid import _search

RESEARCH_DIR = "notes/research/"


def run_research(
    cfg: Settings, name: str | None = None, force: bool = False
) -> list[dict]:
    """Run due saved searches and write one review note of genuinely new hits."""
    conn = sqlite.connect(cfg.db_path)
    written: list[dict] = []
    try:
        current = datetime.now(UTC)
        for row in saved_store.saved_searches(conn):
            if name and row["name"] != name:
                continue
            frequency = row["frequency"] or "off"
            if frequency == "off" and not force:
                continue
            if not force and row["last_research"]:
                try:
                    elapsed = current - datetime.fromisoformat(row["last_research"])
                except ValueError:
                    elapsed = timedelta(days=99)
                if elapsed.days < (1 if frequency == "daily" else 7):
                    continue

            hits = _search(conn, cfg, row["query"], k=12)
            seen = saved_store.research_seen(conn, row["query"])
            fresh = [
                hit
                for hit in hits
                if hit["path"] not in seen
                and not hit["path"].startswith((RESEARCH_DIR, "notes/digest/"))
            ]
            if not fresh:
                saved_store.touch_research(conn, int(row["id"]), now())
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
                saved_store.mark_research_seen(conn, row["query"], hit["path"], now())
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
            saved_store.touch_research(conn, int(row["id"]), now())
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
