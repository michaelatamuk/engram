"""CSV, code, bookmarks, feeds and chat exports become notes."""

from __future__ import annotations

import csv
import io
import re
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

from ....config import Settings
from ...content.notes.write import write_note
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
    """Turn a plain-text chat export into a readable transcript."""
    data = path.read_bytes()
    text = data.decode("utf-8", errors="replace")
    body_lines: list[str] = []
    matched = 0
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
