"""Saved reading items and their status."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime

import yaml

from ....config import Settings
from ....core.errors import EngramError
from ....core.text.slug import slugify
from ....parse import frontmatter
from ....parse import url as url_reader
from ....store.sqlite import highlights as highlight_store
from ...content.notes.properties import set_property
from ...content.notes.write import write_note

READING_DIR = "reading/"


def save_reading(cfg: Settings, url: str, author: str = "") -> dict:
    """Fetch a page once, keep the readable text in a saved item."""
    title, text = url_reader.fetch(url)
    stamp = datetime.now(UTC).astimezone()
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:8]
    slug = slugify(title or "reading")
    rel = f"{READING_DIR}{stamp.date().isoformat()}-{slug}-{digest}.md"
    if (cfg.vault / rel).exists():
        return {"path": rel, "duplicate": True}

    front = {
        "url": url,
        "title": title or "Reading",
        "author": author,
        "saved": stamp.isoformat(timespec="seconds"),
        "status": "unread",
        "tags": ["reading"],
    }
    body = f"{text.strip()}\n"
    content = "---\n" + yaml.safe_dump(
        front, allow_unicode=True, sort_keys=False
    ).rstrip() + "\n---\n" + body
    return {**write_note(cfg, rel, content), "duplicate": False}


def reading_items(conn, cfg: Settings) -> list[dict]:
    folder = cfg.vault / READING_DIR.rstrip("/")
    items: list[dict] = []
    if not folder.is_dir():
        return items
    for path in sorted(folder.glob("*.md")):
        rel = str(path.relative_to(cfg.vault)).replace("\\", "/")
        meta, body = frontmatter.split(
            path.read_text(encoding="utf-8", errors="replace")
        )
        items.append(
            {
                "path": rel,
                "title": str(meta.get("title") or path.stem),
                "url": str(meta.get("url") or ""),
                "author": str(meta.get("author") or ""),
                "saved": str(meta.get("saved") or ""),
                "status": str(meta.get("status") or "unread"),
                "source_type": str(
                    meta.get("source_type")
                    or ("pdf" if path.suffix.lower() == ".pdf" else "web")
                ),
                "highlights": highlight_store.highlight_count(conn, rel),
                "words": len(body.split()),
            }
        )
    return items


def set_reading_status(cfg: Settings, rel: str, status: str) -> dict:
    if status not in {"unread", "reading", "done"}:
        raise EngramError("status must be unread, reading or done")
    return set_property(cfg, rel, "status", status)
