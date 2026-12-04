"""Create and revoke read-only public links to notes."""

from __future__ import annotations

import hashlib
import secrets

from ...config import Settings
from ...core.errors import EngramError
from ...store import sqlite
from ...store.sqlite import shares as share_store
from ..clock import now
from ..content.notes.paths import resolve_note

PUBLIC_PREFIX = "/s/"


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_share(cfg: Settings, path: str) -> dict:
    rel = path.strip()
    if not rel or not resolve_note(cfg, rel).is_file():
        raise EngramError(f"not found: {path}")
    token = secrets.token_urlsafe(24)
    share_id = _digest(token)
    created = now()
    conn = sqlite.connect(cfg.db_path)
    try:
        share_store.replace(conn, share_id, rel, created)
        conn.commit()
    finally:
        conn.close()
    return {"id": share_id, "token": token, "path": rel, "created": created}


def list_shares(cfg: Settings) -> list[dict]:
    conn = sqlite.connect(cfg.db_path)
    try:
        rows = share_store.list_all(conn)
    finally:
        conn.close()
    return [
        {"id": row["id"], "path": row["path"], "created": row["created"]}
        for row in rows
    ]


def revoke_share(cfg: Settings, share_id: str) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        removed = share_store.remove(conn, share_id)
        conn.commit()
    finally:
        conn.close()
    return {"revoked": removed}


def resolve_share(cfg: Settings, token: str) -> str:
    if not token:
        raise EngramError("missing share token")
    conn = sqlite.connect(cfg.db_path)
    try:
        row = share_store.get(conn, _digest(token))
    finally:
        conn.close()
    if row is None:
        raise EngramError("share link not found")
    if not resolve_note(cfg, row["path"]).is_file():
        raise EngramError("shared note no longer exists")
    return str(row["path"])
