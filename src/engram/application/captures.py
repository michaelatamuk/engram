"""Capture text, uploads, attachments, URLs and audio into the vault."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from ..config import Settings
from ..core.errors import EngramError
from ..core.text.slug import slugify
from ..parse import frontmatter
from ..parse import url as url_reader
from ..providers import llm
from ..store import sqlite
from .indexing.ingest import ingest
from .notes.write import write_note

ATTACHMENT_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".pdf",
    ".mp3",
    ".m4a",
    ".wav",
    ".webm",
    ".ogg",
    ".zip",
}
NOTE_SUFFIXES = {".md", ".markdown", ".txt"}
NOTE_UPLOAD_LIMIT = 10 * 1024 * 1024
ATTACHMENT_LIMIT = 25 * 1024 * 1024
AUDIO_SUFFIXES = {".m4a", ".mp3", ".wav", ".webm", ".ogg", ".flac"}


def _front_matter(created: str, source: str, tags: tuple[str, ...]) -> str:
    tag_list = ", ".join(json.dumps(tag, ensure_ascii=False) for tag in tags)
    return (
        "---\n"
        f"created: {json.dumps(created)}\n"
        f"source: {json.dumps(source, ensure_ascii=False)}\n"
        f"tags: [{tag_list}]\n"
        "---\n"
    )


def add_capture(
    cfg: Settings,
    text: str,
    source: str = "text",
    tags: tuple[str, ...] = (),
    title: str | None = None,
    index: bool = True,
) -> dict:
    """Write text into inbox/ and index it. Returns path and duplicate flag."""
    body = text.strip()
    if not body:
        raise EngramError("nothing to capture")

    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    created = datetime.now(UTC).astimezone().isoformat(timespec="seconds")

    conn = sqlite.connect(cfg.db_path)
    try:
        existing = sqlite.find_capture(conn, digest)
        if existing is not None and (cfg.vault / existing["path"]).is_file():
            return {"path": existing["path"], "duplicate": True}

        heading = (title or body.splitlines()[0] or "Capture").strip()[:80]
        rel = f"inbox/{created[:10]}-{slugify(heading)}-{digest[:8]}.md"
        target = cfg.vault / rel
        target.parent.mkdir(parents=True, exist_ok=True)

        content = _front_matter(created, source, tags)
        if not body.lstrip().startswith("#"):
            content += f"# {heading}\n\n"
        content += body + "\n"
        target.write_text(content, encoding="utf-8")

        sqlite.save_capture(conn, digest, rel, created)
        conn.commit()
        if index:
            ingest(conn, cfg)
        return {"path": rel, "duplicate": False}
    finally:
        conn.close()


def triage(cfg: Settings) -> list[dict]:
    inbox = cfg.vault / "inbox"
    if not inbox.is_dir():
        return []

    pending: list[dict] = []
    for path in sorted(inbox.glob("*.md")):
        meta, body = frontmatter.split(
            path.read_text(encoding="utf-8", errors="replace")
        )
        if frontmatter.tags_of(meta):
            continue
        title = next(
            (line[2:].strip() for line in body.splitlines() if line.startswith("# ")),
            path.stem,
        )
        pending.append(
            {
                "path": str(path.relative_to(cfg.vault)).replace("\\", "/"),
                "title": title,
                "created": str(meta.get("created", "")),
            }
        )
    return pending


def safe_filename(name: str) -> str:
    """A file name that cannot escape its folder or upset Windows."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", Path(name).name).strip(".-")
    cleaned = cleaned[:80]
    return cleaned or "upload"


def _unique_note_path(cfg: Settings, name: str) -> str:
    stem = Path(name).stem or "capture"
    slug = slugify(stem)[:60] or "capture"
    stamp = datetime.now(UTC).astimezone().date().isoformat()
    base = f"inbox/{stamp}-{slug}"
    candidate = f"{base}.md"
    counter = 2
    while (cfg.vault / candidate).exists():
        candidate = f"{base}-{counter}.md"
        counter += 1
    return candidate


def upload_note(cfg: Settings, filename: str, data: bytes) -> dict:
    """A dropped markdown/text file becomes an indexed inbox note."""
    if len(data) > NOTE_UPLOAD_LIMIT:
        raise EngramError("the note is larger than 10 MB")
    name = safe_filename(filename)
    if Path(name).suffix.lower() not in NOTE_SUFFIXES:
        raise EngramError(f"cannot capture {name} as a note")

    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("utf-8", errors="replace")

    rel = _unique_note_path(cfg, name)
    if frontmatter.split(text)[0]:
        content = text
    else:
        content = _front_matter(
            datetime.now(UTC).astimezone().isoformat(timespec="seconds"),
            f"upload:{name}",
            (),
        )
        if not text.lstrip().startswith("#"):
            content += f"# {Path(name).stem}\n\n"
        content += text.strip() + "\n"

    write_note(cfg, rel, content)
    return {"path": rel, "kind": "note"}


def save_attachment(cfg: Settings, filename: str, data: bytes) -> dict:
    """Images and files go to vault/attachments/, deduplicated by content."""
    if len(data) > ATTACHMENT_LIMIT:
        raise EngramError("the file is larger than 25 MB")
    name = safe_filename(filename)
    suffix = Path(name).suffix.lower()
    if suffix not in ATTACHMENT_SUFFIXES:
        raise EngramError(f"file type not allowed: {suffix or 'none'}")

    digest = hashlib.sha256(data).hexdigest()
    folder = cfg.vault / "attachments"
    folder.mkdir(parents=True, exist_ok=True)

    for existing in folder.glob(f"{digest[:8]}-*"):
        return {
            "path": "attachments/" + existing.name,
            "kind": "attachment",
            "duplicate": True,
        }

    target_name = f"{digest[:8]}-{name}"
    (folder / target_name).write_bytes(data)
    return {
        "path": "attachments/" + target_name,
        "kind": "attachment",
        "duplicate": False,
    }


def attachment_file(cfg: Settings, rel: str) -> Path:
    """Resolve an attachment path; anything outside attachments/ is rejected."""
    folder = (cfg.vault / "attachments").resolve()
    target = (cfg.vault / rel).resolve()
    if target != folder and folder not in target.parents:
        raise EngramError("not an attachment")
    if not target.is_file():
        raise EngramError(f"not found: {rel}")
    return target


def capture_url(cfg: Settings, url: str, tags: tuple[str, ...] = ()) -> dict:
    """Fetch a page (SSRF-guarded) and capture its readable text."""
    title, text = url_reader.fetch(url)
    return add_capture(cfg, text, source=url, tags=tags, title=title)


def import_audio_data(
    cfg: Settings,
    filename: str,
    data: bytes,
    title: str | None = None,
    tags: tuple[str, ...] = (),
) -> dict:
    suffix = Path(filename).suffix.lower()
    if suffix not in AUDIO_SUFFIXES:
        raise EngramError("audio must be m4a, mp3, wav, webm, ogg or flac")
    if len(data) > ATTACHMENT_LIMIT:
        raise EngramError("the recording is larger than 25 MB")
    text = llm.transcribe(data, filename, cfg)
    if not text:
        raise EngramError("the recording had no speech")
    return add_capture(
        cfg,
        text,
        source=f"audio:{filename}",
        tags=tags,
        title=title or Path(filename).stem,
    )


def import_audio(
    cfg: Settings,
    source: Path,
    title: str | None = None,
    tags: tuple[str, ...] = (),
) -> dict:
    """Transcribe a recording and put the text in the inbox."""
    if source.suffix.lower() not in AUDIO_SUFFIXES:
        raise EngramError("audio must be m4a, mp3, wav, webm, ogg or flac")
    return import_audio_data(
        cfg, source.name, source.read_bytes(), title=title, tags=tags
    )
