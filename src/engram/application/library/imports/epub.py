"""EPUB books become readable markdown notes."""

from __future__ import annotations

import zipfile
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

from ....config import Settings
from ...content.notes.write import write_note
from .common import note, path_for, stamp

CONTAINER = "{urn:oasis:names:tc:opendocument:xmlns:container}rootfile"
OPF = "{http://www.idpf.org/2007/opf}"
DC = "{http://purl.org/dc/elements/1.1/}"


class _Text(HTMLParser):
    """Collect readable blocks from XHTML without pulling in BeautifulSoup."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[tuple[str, str]] = []
        self._current: list[str] = []
        self._skip = 0
        self._heading = 0
        self._list_item = False

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in {"script", "style", "head", "nav"}:
            self._skip += 1
            return
        if tag in {"h1", "h2", "h3"}:
            self._flush()
            self._heading = int(tag[1])
        elif tag in {"p", "div", "blockquote", "section", "article"}:
            self._flush()
        elif tag == "li":
            self._flush()
            self._list_item = True
        elif tag == "br":
            self._current.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "head", "nav"}:
            self._skip = max(0, self._skip - 1)
            return
        if tag in {
            "h1",
            "h2",
            "h3",
            "p",
            "div",
            "blockquote",
            "section",
            "article",
            "li",
        }:
            self._flush()

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        self._current.append(data)

    def _flush(self) -> None:
        text = " ".join("".join(self._current).split())
        if text:
            kind = (
                f"h{self._heading}"
                if self._heading
                else ("li" if self._list_item else "p")
            )
            self.blocks.append((kind, text))
        self._current = []
        self._heading = 0
        self._list_item = False


def _blocks(html: str) -> list[tuple[str, str]]:
    parser = _Text()
    parser.feed(html)
    parser.close()
    parser._flush()
    return parser.blocks


def import_epub(cfg: Settings, path: Path) -> dict:
    """Extract an EPUB spine into one readable markdown note."""
    data = path.read_bytes()
    with zipfile.ZipFile(path) as archive:
        try:
            container = ElementTree.fromstring(
                archive.read("META-INF/container.xml")
            )
            rootfile = container.find(f".//{CONTAINER}")
            opf_path = (
                rootfile.get("full-path") if rootfile is not None else None
            )
            if not opf_path:
                raise ValueError("EPUB has no package document")
            opf = ElementTree.fromstring(archive.read(opf_path))
            title = (opf.findtext(f".//{DC}title") or path.stem).strip()
            author = (opf.findtext(f".//{DC}creator") or "").strip()
            manifest = {
                item.get("id"): item.get("href")
                for item in opf.findall(f".//{OPF}manifest/{OPF}item")
                if item.get("id") and item.get("href")
            }
            spine: list[str] = []
            for item in opf.findall(f".//{OPF}spine/{OPF}itemref"):
                href = manifest.get(item.get("idref"))
                if isinstance(href, str):
                    spine.append(href)
            base = Path(opf_path).parent
            chapters: list[str] = []
            for href in spine:
                name = str((base / href).as_posix()).lstrip("./")
                try:
                    html = archive.read(name).decode(
                        "utf-8", errors="replace"
                    )
                except KeyError:
                    continue
                blocks = _blocks(html)
                if not blocks:
                    continue
                lines: list[str] = []
                for kind, text in blocks:
                    if kind == "h1":
                        lines.append(f"## {text}")
                    elif kind in {"h2", "h3"}:
                        lines.append(f"### {text}")
                    elif kind == "li":
                        lines.append(f"- {text}")
                    else:
                        lines.append(text)
                if lines:
                    chapters.append("\n\n".join(lines))
        except (KeyError, ElementTree.ParseError, ValueError) as exc:
            raise RuntimeError(f"cannot read the EPUB: {exc}") from exc

    if not chapters:
        raise RuntimeError("the EPUB has no readable chapters")

    body = f"# {title}\n\n"
    if author:
        body += f"> {author}\n\n"
    body += "\n\n".join(chapters)
    front = {
        "title": title,
        "author": author,
        "saved": stamp(),
        "status": "unread",
        "source_type": "epub",
        "tags": ["reading", "epub"],
    }
    rel = path_for("reading", title, data)
    write_note(cfg, rel, note(front, body))
    return {"imported": 1, "chapters": len(chapters)}
