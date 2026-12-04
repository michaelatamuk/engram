"""Scheduling metadata for automatic IMAP pulls."""

from __future__ import annotations

from datetime import UTC, datetime

from ...config import Settings
from ...store import sqlite
from ...store.sqlite import meta as meta_store

_LAST = "email.last_pull"
_ERROR = "email.last_error"


def email_status(cfg: Settings) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        last = meta_store.meta_get(conn, _LAST) or ""
        error = meta_store.meta_get(conn, _ERROR) or ""
    finally:
        conn.close()
    return {
        "auto_minutes": cfg.email_poll_minutes,
        "last_pull": last,
        "last_error": error,
    }


def email_due(cfg: Settings, now: datetime | None = None) -> bool:
    if cfg.email_poll_minutes <= 0:
        return False
    conn = sqlite.connect(cfg.db_path)
    try:
        last = meta_store.meta_get(conn, _LAST) or ""
    finally:
        conn.close()
    if not last:
        return True
    try:
        previous = datetime.fromisoformat(last)
    except ValueError:
        return True
    if previous.tzinfo is None:
        previous = previous.replace(tzinfo=UTC)
    current = now or datetime.now(UTC)
    elapsed = (current - previous).total_seconds()
    return elapsed >= cfg.email_poll_minutes * 60


def mark_email_pull(cfg: Settings, error: str = "") -> None:
    conn = sqlite.connect(cfg.db_path)
    try:
        meta_store.meta_set(
            conn, _LAST, datetime.now(UTC).isoformat(timespec="seconds")
        )
        meta_store.meta_set(conn, _ERROR, error.strip())
        conn.commit()
    finally:
        conn.close()
