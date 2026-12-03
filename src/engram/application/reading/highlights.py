"""Highlight listing, promotion to a note, and text export."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from ...config import Settings
from ...core.errors import EngramError
from ...core.text.slug import slugify
from ...store import sqlite
from ..clock import now
from ..notes.write import write_note


def highlight_all(conn, query: str = "") -> list[dict]:
    rows = sqlite.all_highlights(conn)
    tags: dict[str, list[str]] = {}
    for row in conn.execute(
        "SELECT f.path, t.tag FROM tags t JOIN files f ON f.id = t.file_id"
    ):
        tags.setdefault(row["path"], []).append(row["tag"])

    found: list[dict] = []
    needle = query.strip().lower()
    for row in rows:
        haystack = f"{row['quote']} {row['comment']} {row['path']}".lower()
        if needle and needle not in haystack:
            continue
        found.append(
            {
                "id": row["id"],
                "path": row["path"],
                "quote": row["quote"],
                "comment": row["comment"],
                "start_off": row["start_off"],
                "end_off": row["end_off"],
                "created": row["created"],
                "color": row["color"],
                "orphaned": bool(row["orphaned"]),
                "page": row["page"],
                "rects": json.loads(row["rects"]) if row["rects"] else [],
                "tags": tags.get(row["path"], []),
            }
        )
    return found


def highlight_to_note(cfg: Settings, highlight_id: int) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        row = sqlite.highlight(conn, highlight_id)
    finally:
        conn.close()
    if row is None:
        raise EngramError(f"no highlight {highlight_id}")

    source = row["path"]
    title = Path(source).stem
    slug = slugify(row["quote"][:50])
    rel = f"notes/highlight-{highlight_id}-{slug}.md"
    if (cfg.vault / rel).is_file():
        return {"path": rel, "duplicate": True}

    comment = row["comment"].strip()
    date = str(row["created"])[:10]
    body = (
        f"# Highlight from {title}\n\n"
        f"> {row['quote']}\n\n"
        + (f"{comment}\n\n" if comment else "")
        + f"Source: [[{Path(source).with_suffix('').as_posix()}]] · {date}\n"
    )
    content = (
        "---\n"
        + yaml.safe_dump(
            {"created": now(), "source": source, "tags": ["highlight"]},
            allow_unicode=True,
            sort_keys=False,
        ).rstrip()
        + "\n---\n"
        + body
    )
    return {**write_note(cfg, rel, content), "duplicate": False}


def export_highlight(cfg: Settings, highlight_id: int) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        row = sqlite.highlight(conn, highlight_id)
    finally:
        conn.close()
    if row is None:
        raise EngramError(f"no highlight {highlight_id}")
    text = (
        f"> {row['quote']}\n\n"
        f"— [[{Path(row['path']).with_suffix('').as_posix()}]]"
        f", {str(row['created'])[:10]}\n"
    )
    if row["comment"]:
        text += f"\n{row['comment']}\n"
    return {"text": text, "filename": f"highlight-{highlight_id}.md"}
