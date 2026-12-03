"""Import Apple Notes / HTML exports as markdown notes."""

from __future__ import annotations

import re
import shutil
import tempfile
import zipfile
from html.parser import HTMLParser
from pathlib import Path

import yaml

from ....config import Settings
from ....core.errors import EngramError
from ....store import sqlite
from ...content.indexing.ingest import ingest
from ...content.notes.paths import resolve_note

_BLOCKS = {
    "p",
    "div",
    "br",
    "li",
    "tr",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "blockquote",
    "pre",
}
_MAX_HTML = 2_000_000
_MAX_ZIP = 50_000_000


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title: list[str] = []
        self.h1: list[str] = []
        self.images: list[str] = []
        self._in_title = False
        self._in_h1 = False
        self._skip = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in {"script", "style"}:
            self._skip += 1
            return
        if tag == "title":
            self._in_title = True
        if tag == "h1":
            self._in_h1 = True
        if tag in _BLOCKS:
            self.parts.append("\n")
        if tag == "img":
            source = dict(attrs).get("src")
            if source:
                self.images.append(source)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"}:
            self._skip = max(self._skip - 1, 0)
            return
        if tag == "title":
            self._in_title = False
        if tag == "h1":
            self._in_h1 = False
        if tag in _BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        if self._in_title:
            self.title.append(data)
        if self._in_h1:
            self.h1.append(data)
        self.parts.append(data)

    def text(self) -> str:
        raw = "".join(self.parts)
        lines = [
            re.sub(r"[ \t]+", " ", line).strip() for line in raw.splitlines()
        ]
        return "\n\n".join(line for line in lines if line)


def _slug(value: str, fallback: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:80]
    return slug or fallback


def _parse(path: Path) -> tuple[str, str, list[str]]:
    if path.stat().st_size > _MAX_HTML:
        raise EngramError(f"HTML file is too large: {path.name}")
    parser = _Text()
    parser.feed(path.read_text(encoding="utf-8", errors="replace"))
    parser.close()
    title = (
        " ".join(parser.h1).strip()
        or " ".join(parser.title).strip()
        or path.stem
    )
    return title.replace("\n", " "), parser.text(), parser.images


def _copy_image(source: str, base: Path, folder: Path) -> str | None:
    if source.startswith(("http://", "https://", "data:")):
        return None
    rel = Path(source.replace("\\", "/"))
    if rel.is_absolute() or ".." in rel.parts:
        return None
    origin = (base / rel).resolve()
    if base.resolve() not in origin.parents or not origin.is_file():
        return None
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / origin.name
    shutil.copy2(origin, destination)
    return f"attachments/{folder.name}/{destination.name}"


def _write_note(
    cfg: Settings, target: str, source: Path, index: int
) -> tuple[str, int, int]:
    title, body, images = _parse(source)
    paragraphs = body.split("\n\n")
    if paragraphs and paragraphs[0].strip() == title:
        body = "\n\n".join(paragraphs[1:])
    slug = _slug(title, f"apple-{index}")
    folder = cfg.vault / "attachments" / slug
    markdown_images: list[str] = []
    copied = 0
    for image in images:
        path = _copy_image(image, source.parent, folder)
        if path:
            markdown_images.append(f"![{Path(path).name}]({path})")
            copied += 1
    if markdown_images:
        body = f"{body}\n\n" + "\n\n".join(markdown_images)

    front = yaml.safe_dump(
        {"title": title, "source": "apple-notes", "tags": ["imported"]},
        allow_unicode=True,
        sort_keys=False,
    ).rstrip()
    text = f"---\n{front}\n---\n# {title}\n\n{body.strip()}\n"

    rel = f"{target}/{slug}.md"
    destination = resolve_note(cfg, rel)
    if destination.is_file():
        if destination.read_text(encoding="utf-8", errors="replace") == text:
            return rel, copied, 0
        counter = 2
        while destination.is_file():
            rel = f"{target}/{slug}-{counter}.md"
            destination = resolve_note(cfg, rel)
            counter += 1
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text, encoding="utf-8")
    return rel, copied, 1


def _html_files(root: Path) -> list[Path]:
    return sorted(
        path
        for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in {".html", ".htm"}
    )


def _extract_zip(path: Path) -> tempfile.TemporaryDirectory:
    tmp = tempfile.TemporaryDirectory()
    root = Path(tmp.name)
    try:
        with zipfile.ZipFile(path) as archive:
            total = sum(item.file_size for item in archive.infolist())
            if total > _MAX_ZIP:
                raise EngramError("zip is too large")
            for item in archive.infolist():
                rel = Path(item.filename)
                if rel.is_absolute() or ".." in rel.parts:
                    continue
                if item.file_size > _MAX_ZIP:
                    continue
                archive.extract(item, root)
    except zipfile.BadZipFile as exc:
        tmp.cleanup()
        raise EngramError("this file is not a zip archive") from exc
    except Exception:
        tmp.cleanup()
        raise
    return tmp


def import_html_notes(
    cfg: Settings, path: Path, target: str = "inbox/apple"
) -> dict[str, int]:
    """Import an HTML file, a folder of HTML or a zip; index once."""
    folder = target.strip().strip("/")
    if not folder or ".." in Path(folder).parts:
        raise EngramError("target must stay inside the vault")

    cleanup: tempfile.TemporaryDirectory | None = None
    if path.is_file() and path.suffix.lower() in {".html", ".htm"}:
        files = [path]
    elif path.is_dir():
        files = _html_files(path)
    elif path.suffix.lower() == ".zip":
        cleanup = _extract_zip(path)
        files = _html_files(Path(cleanup.name))
    else:
        raise EngramError("expected an HTML file, a folder or a zip")

    if not files:
        if cleanup:
            cleanup.cleanup()
        raise EngramError("no HTML files found")

    imported = 0
    skipped = 0
    attachments = 0
    try:
        for index, source in enumerate(files, start=1):
            _, copied, written = _write_note(cfg, folder, source, index)
            attachments += copied
            if written:
                imported += 1
            else:
                skipped += 1
    finally:
        if cleanup:
            cleanup.cleanup()

    conn = sqlite.connect(cfg.db_path)
    try:
        ingest(conn, cfg)
    finally:
        conn.close()
    return {
        "notes": len(files),
        "imported": imported,
        "skipped": skipped,
        "attachments": attachments,
    }
