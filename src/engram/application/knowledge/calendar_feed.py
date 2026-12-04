"""A revocable token for calendar apps that cannot send Basic auth."""

from __future__ import annotations

import hashlib
import hmac
import secrets

from ...config import Settings
from ...store import sqlite
from ...store.sqlite import meta as meta_store
from ..clock import now

_KEY = "calendar.feed_hash"
_CREATED = "calendar.feed_created"
PATH = "/api/calendar.ics"


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_calendar_feed(cfg: Settings) -> dict:
    """Create or rotate the feed token; the raw token is returned once."""
    token = secrets.token_urlsafe(32)
    created = now()
    conn = sqlite.connect(cfg.db_path)
    try:
        meta_store.meta_set(conn, _KEY, _digest(token))
        meta_store.meta_set(conn, _CREATED, created)
        conn.commit()
    finally:
        conn.close()
    return {"token": token, "path": PATH, "created": created}


def calendar_feed_status(cfg: Settings) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        digest = meta_store.meta_get(conn, _KEY) or ""
        created = meta_store.meta_get(conn, _CREATED) or ""
    finally:
        conn.close()
    return {"enabled": bool(digest), "created": created}


def revoke_calendar_feed(cfg: Settings) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        meta_store.meta_set(conn, _KEY, "")
        meta_store.meta_set(conn, _CREATED, "")
        conn.commit()
    finally:
        conn.close()
    return {"enabled": False, "created": ""}


def check_calendar_feed(cfg: Settings, token: str) -> bool:
    if not token:
        return False
    conn = sqlite.connect(cfg.db_path)
    try:
        digest = meta_store.meta_get(conn, _KEY) or ""
    finally:
        conn.close()
    return bool(digest) and hmac.compare_digest(digest, _digest(token))
