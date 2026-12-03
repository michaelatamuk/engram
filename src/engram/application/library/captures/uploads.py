"""Uploaded notes and attachments, deduplicated and kept inside the vault."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime
from pathlib import Path

from ....config import Settings
from ....core.errors import EngramError
from ....core.text.slug import slugify
from ....parse import frontmatter
from ...content.notes.write import write_note
from .capture import _front_matter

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
