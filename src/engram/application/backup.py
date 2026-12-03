"""Backup, restore and export."""

from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
import sqlite3
import tempfile
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from ..config import Settings
from ..core.errors import EngramError
from ..parse import frontmatter
from ..store import sqlite

BACKUP_VERSION = 1


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def backup(cfg: Settings, target: Path, with_index: bool = False) -> dict:
    """A zip of the vault plus a SHA-256 manifest. The index is optional."""
    target = target.expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    vault = cfg.vault.resolve()
    files: dict[str, str] = {}

    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(vault.rglob("*")):
            if not path.is_file():
                continue
            parts = path.relative_to(vault).parts
            if any(part in {".engram-trash", ".git"} for part in parts):
                continue
            rel = str(path.relative_to(vault)).replace("\\", "/")
            data = path.read_bytes()
            files[rel] = hashlib.sha256(data).hexdigest()
            archive.writestr(f"vault/{rel}", data)

        if with_index and cfg.db_path.is_file():
            conn = sqlite.connect(cfg.db_path)
            try:
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                temp = cfg.db_path.with_suffix(".backup.db")
                copy = sqlite3.connect(temp)
                conn.backup(copy)
                copy.close()
                archive.write(temp, "index/index.db")
                temp.unlink(missing_ok=True)
            finally:
                conn.close()

        manifest = {
            "version": BACKUP_VERSION,
            "created": _now(),
            "files": files,
            "index": bool(with_index),
        }
        archive.writestr(
            "manifest.json",
            json.dumps(manifest, ensure_ascii=False, indent=2),
        )

    return {"archive": str(target), "files": len(files), "index": with_index}


def restore(cfg: Settings, source: Path, force: bool = False) -> dict:
    """Verify the manifest, then write the vault and rebuild the index."""
    from .. import api as core_api

    source = source.expanduser().resolve()
    if not source.is_file():
        raise EngramError(f"no backup at {source}")

    with zipfile.ZipFile(source) as archive:
        try:
            manifest = json.loads(archive.read("manifest.json"))
        except (KeyError, json.JSONDecodeError) as exc:
            raise EngramError("this file has no readable manifest") from exc
        if int(manifest.get("version", 0)) > BACKUP_VERSION:
            raise EngramError("this backup was written by a newer engram")
        files = manifest.get("files") or {}

        for rel, expected in files.items():
            try:
                data = archive.read(f"vault/{rel}")
            except KeyError as exc:
                raise EngramError(f"the backup is missing {rel}") from exc
            if hashlib.sha256(data).hexdigest() != expected:
                raise EngramError(f"{rel} does not match its checksum")

        existing = [
            path
            for path in cfg.vault.rglob("*")
            if path.is_file()
            and path.relative_to(cfg.vault).as_posix() != "README.md"
        ]
        if existing and not force:
            raise EngramError(
                "the vault is not empty; pass force to replace it"
            )

        for rel in files:
            target = core_api.resolve_note(cfg, rel)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(f"vault/{rel}"))

    conn = sqlite.connect(cfg.db_path)
    try:
        core_api.ingest(conn, cfg, full=True)
        counts = dict(sqlite.counts(conn))
    finally:
        conn.close()
    return {"restored": len(files), **counts}


def export_note(cfg: Settings, rel: str, as_html: bool = False) -> dict:
    from .. import api as core_api

    target = core_api.resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"not found: {rel}")
    text = target.read_text(encoding="utf-8", errors="replace")
    if not as_html:
        return {"text": text, "filename": Path(rel).name, "media": "text/markdown"}
    meta, body = frontmatter.split(text)
    title = str(meta.get("title") or Path(rel).stem)
    paragraphs = [
        f"<p>{html_lib.escape(part.strip()).replace(chr(10), '<br>')}</p>"
        for part in re.split(r"\n\s*\n", body)
        if part.strip()
    ]
    html = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{html_lib.escape(title)}</title></head><body>"
        f"<h1>{html_lib.escape(title)}</h1>"
        + "".join(paragraphs)
        + "</body></html>"
    )
    return {
        "text": html,
        "filename": Path(rel).with_suffix(".html").name,
        "media": "text/html",
    }


def export_digest(cfg: Settings) -> dict:
    from .. import api as core_api

    conn = sqlite.connect(cfg.db_path)
    try:
        data = core_api.digest(conn, cfg)
    finally:
        conn.close()
    text = core_api.render_digest(data)
    return {
        "text": text,
        "filename": f"engram-digest-{data['date']}.md",
        "media": "text/markdown",
    }


def export_vault_bytes(cfg: Settings) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "vault.zip"
        backup(cfg, target)
        return {
            "data": target.read_bytes(),
            "filename": f"engram-vault-{datetime.now(UTC).date().isoformat()}.zip",
            "media": "application/zip",
        }


