"""IMAP connection setup for email capture."""

from __future__ import annotations

import imaplib

from ...config import Settings
from ...core.errors import EngramError


def connect(cfg: Settings):
    if not cfg.imap_host or not cfg.imap_user or not cfg.imap_password:
        raise EngramError(
            "set ENGRAM_IMAP_HOST, ENGRAM_IMAP_USER and ENGRAM_IMAP_PASSWORD"
        )
    box: imaplib.IMAP4
    try:
        if cfg.imap_port == 993:
            box = imaplib.IMAP4_SSL(cfg.imap_host, cfg.imap_port)
        else:
            box = imaplib.IMAP4(cfg.imap_host, cfg.imap_port)
            box.starttls()
    except (OSError, imaplib.IMAP4.error) as exc:
        raise EngramError(f"imap unreachable: {exc}") from exc
    try:
        box.login(cfg.imap_user, cfg.imap_password)
    except imaplib.IMAP4.error as exc:
        box.logout()
        raise EngramError(f"imap login failed: {exc}") from exc
    return box
