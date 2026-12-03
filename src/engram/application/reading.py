"""Saved reading, highlights, reviews and Readwise import."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import yaml

from ..config import Settings
from ..core.errors import EngramError
from ..parse import frontmatter
from ..parse import url as url_reader
from ..store import sqlite

READING_DIR = "reading/"
REVIEW_INTERVALS = (1, 3, 7, 21, 60)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _core():
    from .. import api as core_api

    return core_api


def save_reading(cfg: Settings, url: str, author: str = "") -> dict:
    """Fetch a page once, keep the readable text in a saved item."""
    title, text = url_reader.fetch(url)
    stamp = datetime.now(UTC).astimezone()
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:8]
    slug = _core()._slug(title or "reading")[:60]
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
    return {**_core().write_note(cfg, rel, content), "duplicate": False}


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
                "highlights": sqlite.highlight_count(conn, rel),
                "words": len(body.split()),
            }
        )
    return items


def set_reading_status(cfg: Settings, rel: str, status: str) -> dict:
    if status not in {"unread", "reading", "done"}:
        raise EngramError("status must be unread, reading or done")
    return _core().set_property(cfg, rel, "status", status)


def pdf_file(cfg: Settings, rel: str) -> Path:
    """Resolve a PDF inside the vault; everything else is refused."""
    if Path(rel).suffix.lower() != ".pdf":
        raise EngramError("only PDFs can be read here")
    target = _core().resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"not found: {rel}")
    return target


def pdf_pages(cfg: Settings, rel: str) -> dict:
    target = _core().resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"not found: {rel}")
    try:
        import fitz
    except ImportError:
        raise EngramError(
            "PDF reading needs pymupdf; install engram[parsers]"
        ) from None

    pages: list[dict] = []
    with fitz.open(target) as document:
        for index, page in enumerate(document, start=1):
            pages.append({"page": index, "text": page.get_text()})
    return {"path": rel, "pages": pages}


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
    slug = _core()._slug(row["quote"][:50]) or "highlight"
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
            {"created": _now(), "source": source, "tags": ["highlight"]},
            allow_unicode=True,
            sort_keys=False,
        ).rstrip()
        + "\n---\n"
        + body
    )
    return {**_core().write_note(cfg, rel, content), "duplicate": False}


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


def add_review(cfg: Settings, highlight_id: int) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        if sqlite.highlight(conn, highlight_id) is None:
            raise EngramError(f"no highlight {highlight_id}")
        due = (datetime.now(UTC) + timedelta(days=1)).isoformat(
            timespec="seconds"
        )
        sqlite.add_review(conn, highlight_id, due, 1, _now())
        conn.commit()
    finally:
        conn.close()
    return {
        "highlight_id": highlight_id,
        # Deprecated response alias for clients released against v0.1.1.
        "annotation_id": highlight_id,
        "due": due,
        "interval": 1,
    }


def due_reviews(conn, now: str | None = None, limit: int = 20) -> list[dict]:
    rows = sqlite.due_reviews(conn, now or _now(), min(max(limit, 1), 100))
    return [
        {
            "id": row["id"],
            "highlight_id": row["highlight_id"],
            # Deprecated response alias for clients released against v0.1.1.
            "annotation_id": row["highlight_id"],
            "path": row["path"],
            "quote": row["quote"],
            "comment": row["comment"],
            "due": row["due"],
            "interval": row["interval"],
            "streak": row["streak"],
            "orphaned": bool(row["orphaned"]),
        }
        for row in rows
    ]


def answer_review(cfg: Settings, review_id: int, result: str) -> dict:
    if result not in {"remembered", "forgot", "later"}:
        raise EngramError("result must be remembered, forgot or later")
    conn = sqlite.connect(cfg.db_path)
    try:
        row = sqlite.review_by_id(conn, review_id)
        if row is None:
            raise EngramError(f"no review {review_id}")

        interval = int(row["interval"])
        streak = int(row["streak"])
        if result == "remembered":
            later = [value for value in REVIEW_INTERVALS if value > interval]
            interval = later[0] if later else REVIEW_INTERVALS[-1]
            streak += 1
        elif result == "forgot":
            interval = 1
            streak = 0
        due = (datetime.now(UTC) + timedelta(days=interval)).isoformat(
            timespec="seconds"
        )
        sqlite.update_review(conn, review_id, due, interval, streak, result)
        conn.commit()
    finally:
        conn.close()
    return {"id": review_id, "due": due, "interval": interval, "result": result}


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
            for row in sqlite.all_highlights(conn)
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
            created = str(row.get("Date") or row.get("date") or _now())[:19]

            digest = hashlib.sha256(
                f"{title}|{url}".encode()
            ).hexdigest()[:8]
            slug = _core()._slug(title)[:60]
            rel = notes.get(digest)
            target = cfg.vault / rel if rel else None
            if target is None or not target.is_file():
                rel = f"{READING_DIR}{datetime.now(UTC).date().isoformat()}-{slug}-{digest}.md"
                notes[digest] = rel
                front = {
                    "url": url,
                    "title": title,
                    "author": author,
                    "saved": _now(),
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
                _core().write_note(cfg, rel, content)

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
            _core().write_note(cfg, rel, content)
            body = frontmatter.split(
                path.read_text(encoding="utf-8", errors="replace")
            )[1]
            start = body.find(quote)
            highlight_id = sqlite.add_highlight(
                conn,
                rel,
                quote,
                start if start >= 0 else None,
                start + len(quote) if start >= 0 else None,
                comment,
                created,
                color="amber",
            )
            _core()._index_highlight(conn, cfg, rel, highlight_id, quote, comment)
            existing.add((rel, quote))
            imported += 1
        conn.commit()
    finally:
        conn.close()
    return {"imported": imported, "skipped": skipped, "rows": len(rows)}


