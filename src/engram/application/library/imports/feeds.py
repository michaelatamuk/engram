"""Fetch RSS/Atom entries into the reading queue."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime
from html import unescape
from xml.etree import ElementTree

import yaml

from ....config import Settings
from ....core.text.slug import slugify
from ....parse import frontmatter
from ....parse import url as url_reader
from ...content.notes.write import write_note
from ..reading.pages import READING_DIR

ATOM = {"atom": "http://www.w3.org/2005/Atom"}


def _plain(value: str) -> str:
    text = re.sub(r"<[^>]+>", " ", value)
    return " ".join(unescape(text).split())


def _entries(raw: str) -> tuple[str, list[dict[str, str]]]:
    root = ElementTree.fromstring(raw)
    title = (
        root.findtext("channel/title")
        or root.findtext("atom:title", namespaces=ATOM)
        or "Feed"
    ).strip()
    items: list[dict[str, str]] = []
    for item in root.findall(".//item"):
        link = (item.findtext("link") or "").strip()
        name = (item.findtext("title") or "Untitled").strip()
        summary = item.findtext("description") or ""
        items.append(
            {
                "title": name,
                "url": link,
                "summary": _plain(summary),
            }
        )
    if not items:
        for entry in root.findall(".//atom:entry", ATOM):
            link_node = entry.find("atom:link", ATOM)
            link = link_node.get("href", "") if link_node is not None else ""
            name = (
                entry.findtext("atom:title", namespaces=ATOM) or "Untitled"
            ).strip()
            summary = (
                entry.findtext("atom:summary", namespaces=ATOM)
                or entry.findtext("atom:content", namespaces=ATOM)
                or ""
            )
            items.append(
                {
                    "title": name,
                    "url": link,
                    "summary": _plain(summary),
                }
            )
    return title, items


def _known_urls(cfg: Settings) -> set[str]:
    folder = cfg.vault / READING_DIR.rstrip("/")
    known: set[str] = set()
    if not folder.is_dir():
        return known
    for path in folder.glob("*.md"):
        meta, _ = frontmatter.split(
            path.read_text(encoding="utf-8", errors="replace")
        )
        url = str(meta.get("url") or "").strip()
        if url:
            known.add(url)
    return known


def refresh_feed(cfg: Settings, url: str, limit: int = 10) -> dict:
    """Fetch a feed and add unseen entries as reading notes."""
    target = url.strip()
    if not target:
        raise RuntimeError("missing feed URL")
    raw = url_reader.fetch_raw(target)
    try:
        title, items = _entries(raw)
    except ElementTree.ParseError as exc:
        raise RuntimeError(f"cannot read the feed: {exc}") from exc
    known = _known_urls(cfg)
    imported = 0
    skipped = 0
    for item in items[: max(1, min(limit, 50))]:
        link = item["url"]
        if not link or link in known:
            skipped += 1
            continue
        digest = hashlib.sha256(link.encode("utf-8")).hexdigest()[:8]
        stamp = datetime.now(UTC).astimezone()
        rel = (
            f"{READING_DIR}{stamp.date().isoformat()}-"
            f"{slugify(item['title'] or 'feed')}-{digest}.md"
        )
        body = f"# {item['title']}\n\n"
        if item["summary"]:
            body += f"{item['summary']}\n\n"
        body += f"[Original]({link})\n"
        front = {
            "title": item["title"],
            "url": link,
            "saved": stamp.isoformat(timespec="seconds"),
            "status": "unread",
            "source_type": "feed",
            "tags": ["reading", "feed"],
        }
        header = yaml.safe_dump(
            front, allow_unicode=True, sort_keys=False
        ).rstrip()
        write_note(cfg, rel, f"---\n{header}\n---\n{body}")
        known.add(link)
        imported += 1
    return {"feed": title, "imported": imported, "skipped": skipped}
