"""CSV, code, bookmarks, feeds and chat exports become notes."""

from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

from ....config import Settings
from ...content.notes.write import write_note
from ..captures.uploads import save_attachment
from .common import note, path_for

_WHATSAPP = re.compile(
    r"^\[?(\d{1,2}[/.]\d{1,2}[/.]\d{2,4}),?\s+(\d{1,2}:\d{2}(?::\d{2})?)\]?"
    r"\s*[-–]?\s*([^:]{1,80}):\s*(.*)$"
)


def import_csv(cfg: Settings, path: Path) -> dict:
    """Keep a CSV as a readable markdown table."""
    data = path.read_bytes()
    rows = list(
        csv.reader(io.StringIO(data.decode("utf-8-sig", errors="replace")))
    )
    rows = [row for row in rows if any(cell.strip() for cell in row)]
    if not rows:
        raise RuntimeError("the CSV is empty")
    width = max(len(row) for row in rows)
    rows = [row + [""] * (width - len(row)) for row in rows]
    header = rows[0]
    lines = [
        "| " + " | ".join(cell.replace("|", "\\|") for cell in header) + " |",
        "|" + "|".join("---" for _ in header) + "|",
    ]
    for row in rows[1:]:
        lines.append(
            "| " + " | ".join(cell.replace("|", "\\|") for cell in row) + " |"
        )
    title = path.stem or "Table"
    front = {
        "title": title,
        "source_type": "table",
        "tags": ["import"],
    }
    rel = path_for("imported", title, data)
    write_note(
        cfg, rel, note(front, f"# {title}\n\n" + "\n".join(lines))
    )
    return {"imported": 1, "rows": len(rows) - 1}


def import_code(cfg: Settings, path: Path) -> dict:
    """Keep a source file as a fenced code note."""
    data = path.read_bytes()
    text = data.decode("utf-8", errors="replace")
    language = path.suffix.lstrip(".").lower() or "text"
    title = path.stem or "Source file"
    body = f"# {title}\n\n```{language}\n{text.rstrip()}\n```\n"
    front = {
        "title": title,
        "source_type": "code",
        "tags": ["code", language],
    }
    rel = path_for("imported", title, data)
    write_note(cfg, rel, note(front, body))
    return {"imported": 1, "lines": len(text.splitlines())}


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.items: list[tuple[str, str]] = []
        self._href = ""
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag == "a":
            self._href = dict(attrs).get("href", "")
            self._text = []

    def handle_data(self, data: str) -> None:
        if self._href:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href:
            text = " ".join("".join(self._text).split()) or self._href
            if self._href.startswith(("http://", "https://")):
                self.items.append((text, self._href))
            self._href = ""
            self._text = []


def import_bookmarks(cfg: Settings, path: Path) -> dict:
    """Turn a Netscape bookmarks file into a linked note."""
    data = path.read_bytes()
    parser = _Links()
    parser.feed(data.decode("utf-8", errors="replace"))
    if not parser.items:
        raise RuntimeError("no bookmarks found")
    title = path.stem or "Bookmarks"
    body = f"# {title}\n\n" + "\n".join(
        f"- [{text}]({url})" for text, url in parser.items
    )
    front = {
        "title": title,
        "source_type": "bookmarks",
        "tags": ["import", "bookmarks"],
    }
    rel = path_for("imported", title, data)
    write_note(cfg, rel, note(front, body))
    return {"imported": 1, "links": len(parser.items)}


def import_rss(cfg: Settings, path: Path) -> dict:
    """Turn an RSS or Atom XML file into a linked digest note."""
    data = path.read_bytes()
    try:
        root = ElementTree.fromstring(data)
    except ElementTree.ParseError as exc:
        raise RuntimeError(f"cannot read the feed: {exc}") from exc

    atom = {"atom": "http://www.w3.org/2005/Atom"}
    title = (
        root.findtext("channel/title")
        or root.findtext("atom:title", namespaces=atom)
        or path.stem
        or "Feed"
    ).strip()
    items: list[tuple[str, str, str]] = []
    for item in root.findall(".//item"):
        name = (item.findtext("title") or "Untitled").strip()
        link = (item.findtext("link") or "").strip()
        summary = item.findtext("description") or ""
        items.append((name, link, _plain(summary)))
    if not items:
        for entry in root.findall(".//atom:entry", atom):
            name = (entry.findtext("atom:title", namespaces=atom) or "Untitled").strip()
            link_node = entry.find("atom:link", atom)
            link = link_node.get("href", "") if link_node is not None else ""
            summary = (
                entry.findtext("atom:summary", namespaces=atom)
                or entry.findtext("atom:content", namespaces=atom)
                or ""
            )
            items.append((name, link, _plain(summary)))
    if not items:
        raise RuntimeError("no feed items found")

    lines = [f"# {title}", ""]
    for name, link, summary in items[:200]:
        lines.append(f"## {name}")
        if link:
            lines.append(f"[{link}]({link})")
        if summary:
            lines.append(summary)
        lines.append("")
    front = {
        "title": title,
        "source_type": "feed",
        "tags": ["import", "feed"],
    }
    rel = path_for("imported", title, data)
    write_note(cfg, rel, note(front, "\n".join(lines)))
    return {"imported": 1, "items": len(items)}


def _plain(value: str) -> str:
    text = re.sub(r"<[^>]+>", " ", value)
    return " ".join(unescape(text).split())


def import_history(cfg: Settings, path: Path) -> dict:
    """Turn a Chromium/Edge History SQLite file into a visited-pages note."""
    connection: sqlite3.Connection | None = None
    try:
        connection = sqlite3.connect(
            f"file:{path.as_posix()}?mode=ro", uri=True
        )
        rows = connection.execute(
            "SELECT url, title, visit_count FROM urls "
            "WHERE url LIKE 'http%' ORDER BY visit_count DESC LIMIT 500"
        ).fetchall()
    except sqlite3.Error as exc:
        raise RuntimeError(f"cannot read browser history: {exc}") from exc
    finally:
        if connection is not None:
            connection.close()
    if not rows:
        raise RuntimeError("no browser history found")
    title = "Browser history"
    lines = [f"# {title}", ""]
    for url, name, visits in rows:
        label = str(name or url).replace("[", "\\[").replace("]", "\\]")
        lines.append(f"- [{label}]({url}) · {visits}")
    front = {
        "title": title,
        "source_type": "history",
        "tags": ["import", "history"],
    }
    rel = path_for("imported", title, path.read_bytes())
    write_note(cfg, rel, note(front, "\n".join(lines)))
    return {"imported": 1, "urls": len(rows)}


def import_opml(cfg: Settings, path: Path) -> dict:
    """Turn an OPML feed list into links."""
    data = path.read_bytes()
    try:
        root = ElementTree.fromstring(data)
    except ElementTree.ParseError as exc:
        raise RuntimeError(f"cannot read the OPML: {exc}") from exc
    items: list[tuple[str, str]] = []
    for outline in root.iter("outline"):
        url = outline.get("xmlUrl") or outline.get("htmlUrl") or ""
        text = outline.get("text") or outline.get("title") or url
        if url.startswith(("http://", "https://")):
            items.append((text, url))
    if not items:
        raise RuntimeError("no feeds found")
    title = path.stem or "Feeds"
    body = f"# {title}\n\n" + "\n".join(
        f"- [{text}]({url})" for text, url in items
    )
    front = {
        "title": title,
        "source_type": "feeds",
        "tags": ["import", "feeds"],
    }
    rel = path_for("imported", title, data)
    write_note(cfg, rel, note(front, body))
    return {"imported": 1, "feeds": len(items)}


def import_chat(cfg: Settings, path: Path) -> dict:
    """Turn a plain-text or Slack-style JSON chat export into a transcript."""
    data = path.read_bytes()
    text = data.decode("utf-8", errors="replace")
    body_lines: list[str] = []
    matched = 0
    stripped = text.lstrip()
    if stripped.startswith(("[", "{")):
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            payload = None
        if isinstance(payload, dict):
            payload = payload.get("messages") or payload.get("items") or []
        if isinstance(payload, list):
            for item in payload:
                if not isinstance(item, dict):
                    continue
                message = str(item.get("text") or "").strip()
                if not message:
                    continue
                name = str(
                    item.get("user")
                    or item.get("username")
                    or item.get("name")
                    or "message"
                )
                matched += 1
                body_lines.append(f"**{name}**\n\n{message}\n")
    if not body_lines:
        for line in text.splitlines():
            match = _WHATSAPP.match(line.strip())
            if match:
                matched += 1
                date, time, name, message = match.groups()
                body_lines.append(f"**{name}** · {date} {time}\n\n{message}\n")
            elif line.strip():
                body_lines.append(line)
    if not body_lines:
        raise RuntimeError("the chat export is empty")
    title = path.stem or "Chat export"
    front = {
        "title": title,
        "source_type": "chat",
        "tags": ["import", "chat"],
    }
    rel = path_for("imported", title, data)
    write_note(
        cfg, rel, note(front, f"# {title}\n\n" + "\n\n".join(body_lines))
    )
    return {"imported": 1, "messages": matched}


def _ocr(path: Path) -> str:
    """Optional OCR: works when pytesseract and the tesseract binary exist."""
    try:
        from importlib import import_module

        pytesseract = import_module("pytesseract")
        image_module = import_module("PIL.Image")
    except ImportError:
        return ""
    try:
        return str(
            pytesseract.image_to_string(image_module.open(path))
        ).strip()
    except Exception:  # noqa: BLE001 - a missing OCR engine is not fatal
        return ""


def import_image(cfg: Settings, path: Path) -> dict:
    """Keep an image as a note, with OCR when the optional engine is present."""
    data = path.read_bytes()
    stored = save_attachment(cfg, path.name, data)
    title = path.stem or "Image"
    text = _ocr(path)
    body = f"# {title}\n\n![{title}]({stored['path']})\n"
    if text:
        body += f"\n## Extracted text\n\n{text}\n"
    front = {
        "title": title,
        "source_type": "image",
        "attachment": stored["path"],
        "ocr": bool(text),
        "tags": ["import", "image"],
    }
    rel = path_for("imported", title, data)
    write_note(cfg, rel, note(front, body))
    return {"imported": 1, "attachments": 1, "ocr": 1 if text else 0}
