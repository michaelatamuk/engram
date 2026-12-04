"""Backup and restore the vault, with an optional index snapshot."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import zipfile
from pathlib import Path

from ....config import Settings
from ....core.errors import EngramError
from ....store import sqlite
from ....store.sqlite import meta as meta_store
from ...clock import now
from ...content.indexing.ingest import ingest
from ...content.notes.paths import resolve_note
from .encrypted import decrypt, encrypt, is_encrypted

BACKUP_VERSION = 1


def backup(
    cfg: Settings,
    target: Path,
    with_index: bool = False,
    password: str | None = None,
) -> dict:
    """A zip of the vault plus a SHA-256 manifest. The index is optional."""
    target = target.expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    if password:
        temp = target.with_name(target.name + ".plain.tmp")
        try:
            result = backup(cfg, temp, with_index=with_index)
            target.write_bytes(encrypt(temp.read_bytes(), password))
        finally:
            temp.unlink(missing_ok=True)
        return {
            "archive": str(target),
            "files": result["files"],
            "index": with_index,
            "encrypted": True,
        }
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
            "created": now(),
            "files": files,
            "index": bool(with_index),
        }
        archive.writestr(
            "manifest.json",
            json.dumps(manifest, ensure_ascii=False, indent=2),
        )

    return {
        "archive": str(target),
        "files": len(files),
        "index": with_index,
        "encrypted": False,
    }


def restore(
    cfg: Settings,
    source: Path,
    force: bool = False,
    password: str | None = None,
) -> dict:
    """Restore a plain zip or decrypt a password-protected backup first."""
    source = source.expanduser().resolve()
    raw = source.read_bytes()
    if not is_encrypted(raw):
        return _restore_zip(cfg, source, force)
    temp = source.with_name(source.name + ".decrypted.zip")
    temp.write_bytes(decrypt(raw, password or ""))
    try:
        return _restore_zip(cfg, temp, force)
    finally:
        temp.unlink(missing_ok=True)


def _restore_zip(cfg: Settings, source: Path, force: bool = False) -> dict:
    """Verify the manifest, then write the vault and rebuild the index."""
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
            target = resolve_note(cfg, rel)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(f"vault/{rel}"))

    conn = sqlite.connect(cfg.db_path)
    try:
        ingest(conn, cfg, full=True)
        counts = dict(meta_store.counts(conn))
    finally:
        conn.close()
    return {"restored": len(files), **counts}
