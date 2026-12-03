"""Readwise CSV/JSON import."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import yaml

from ....config import Settings
from ....core.text.slug import slugify
from ....parse import frontmatter
from ....store import sqlite
from ....store.sqlite import highlights as highlight_store
from ...clock import now
from ...content.indexing.highlights import index_highlight
from ...content.notes.write import write_note
from .pages import READING_DIR


def _readwise_rows(path: Path) -> list[dict]:
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data.get("highlights", data) if isinstance(data, dict) else data
        return [row for row in rows if isinstance(row, dict)]

    import csv

    with path.open(encoding="utf-8", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def import_readwise(cfg: Settings, source: Path) -> dict:
    """Readwise CSV/JSON: source note when missing, dedupe by quote."""
    rows = _readwise_rows(source)
    conn = sqlite.connect(cfg.db_path)
    imported = 0
    skipped = 0
    try:
        existing = {
            (row["path"], row["quote"])
            for row in highlight_store.all_highlights(conn)
        }
        notes: dict[str, str] = {}
        for row in rows:
            rel: str | None = None
            quote = str(
                row.get("Highlight") or row.get("quote") or row.get("text") or ""
            ).strip()
            if not quote:
                skipped += 1
                continue
            title = str(
                row.get("Title") or row.get("title") or "Readwise import"
            ).strip()
            url = str(row.get("URL") or row.get("url") or "").strip()
            author = str(row.get("Author") or row.get("author") or "").strip()
            comment = str(row.get("Note") or row.get("note") or "").strip()
            created = str(row.get("Date") or row.get("date") or now())[:19]

            digest = hashlib.sha256(
                f"{title}|{url}".encode()
            ).hexdigest()[:8]
            slug = slugify(title)
            rel = notes.get(digest)
            target = cfg.vault / rel if rel else None
            if target is None or not target.is_file():
                rel = f"{READING_DIR}{datetime.now(UTC).date().isoformat()}-{slug}-{digest}.md"
                notes[digest] = rel
                front = {
                    "url": url,
                    "title": title,
                    "author": author,
                    "saved": now(),
                    "status": "done",
                    "tags": ["reading", "readwise"],
                }
                content = (
                    "---\n"
                    + yaml.safe_dump(
                        front, allow_unicode=True, sort_keys=False
                    ).rstrip()
                    + "\n---\n"
                )
                write_note(cfg, rel, content)

            assert rel is not None
            path = cfg.vault / rel
            body = frontmatter.split(
                path.read_text(encoding="utf-8", errors="replace")
            )[1]
            if (rel, quote) in existing:
                skipped += 1
                continue

            start = body.find(quote)
            content = (
                path.read_text(encoding="utf-8", errors="replace").rstrip()
                + f"\n\n> {quote}\n"
            )
            write_note(cfg, rel, content)
            body = frontmatter.split(
                path.read_text(encoding="utf-8", errors="replace")
            )[1]
            start = body.find(quote)
            highlight_id = highlight_store.add_highlight(
                conn,
                rel,
                quote,
                start if start >= 0 else None,
                start + len(quote) if start >= 0 else None,
                comment,
                created,
                color="amber",
            )
            index_highlight(conn, cfg, rel, highlight_id, quote, comment)
            existing.add((rel, quote))
            imported += 1
        conn.commit()
    finally:
        conn.close()
    return {"imported": imported, "skipped": skipped, "rows": len(rows)}
