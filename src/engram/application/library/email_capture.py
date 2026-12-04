"""Pull mail from IMAP into the inbox as markdown notes."""

from __future__ import annotations

import contextlib
import hashlib
import imaplib
from email import policy
from email.header import decode_header, make_header
from email.message import Message
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from typing import Any

import yaml

from ...config import Settings
from ...core.errors import EngramError
from ...core.text.slug import slugify
from ...store import sqlite
from ...store.sqlite import email as email_store
from ..clock import now
from ..content.notes.write import write_note


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in {"script", "style"}:
            self.skip += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"} and self.skip:
            self.skip -= 1

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.parts.append(data)


def _header(message: Message, name: str) -> str:
    raw = message.get(name) or ""
    try:
        return str(make_header(decode_header(str(raw)))).strip()
    except Exception:  # noqa: BLE001 - a broken header is not fatal
        return str(raw).strip()


def _strip_html(value: str) -> str:
    parser = _Text()
    parser.feed(value)
    return " ".join(" ".join(parser.parts).split())


def _body(message: Message) -> str:
    parts = message.walk() if message.is_multipart() else [message]
    plain: list[str] = []
    html: list[str] = []
    for item in parts:
        part: Any = item
        if part.get_content_disposition() == "attachment":
            continue
        kind = part.get_content_type()
        if kind not in {"text/plain", "text/html"}:
            continue
        try:
            content = part.get_content()
        except (LookupError, UnicodeDecodeError):
            payload = part.get_payload(decode=True) or b""
            content = payload.decode("utf-8", "replace")
        if kind == "text/plain":
            plain.append(str(content))
        else:
            html.append(str(content))
    if plain:
        return "\n".join(plain).strip()
    if html:
        return _strip_html("\n".join(html))
    return ""


def _received(message: Message) -> str:
    try:
        return parsedate_to_datetime(str(message.get("Date"))).date().isoformat()
    except (TypeError, ValueError):
        return now()[:10]


def _connect(cfg: Settings):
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


def pull_email(cfg: Settings, limit: int | None = None) -> dict:
    """Import the newest messages and skip ids that were seen before."""
    wanted = min(max(limit or cfg.email_limit, 1), 200)
    box = _connect(cfg)
    checked = 0
    imported = 0
    skipped = 0
    conn = sqlite.connect(cfg.db_path)
    try:
        typ, _ = box.select(f'"{cfg.imap_folder}"', readonly=True)
        if typ != "OK":
            raise EngramError(f"cannot open imap folder {cfg.imap_folder!r}")
        typ, data = box.search(None, "ALL")
        if typ != "OK" or not data or not data[0]:
            return {"checked": 0, "imported": 0, "skipped": 0}
        ids = data[0].split()[-wanted:]
        for number in reversed(ids):
            typ, payload = box.fetch(number, "(RFC822)")
            raw = None
            for part in payload or []:
                if isinstance(part, tuple):
                    raw = part[1]
                    break
            if typ != "OK" or raw is None:
                continue
            checked += 1
            message = BytesParser(policy=policy.default).parsebytes(raw)
            message_id = _header(message, "Message-ID")
            if not message_id:
                message_id = hashlib.sha256(raw).hexdigest() + "@engram"
            if email_store.seen(conn, message_id):
                skipped += 1
                continue
            subject = _header(message, "Subject") or "Email"
            received = _received(message)
            digest = hashlib.sha256(message_id.encode()).hexdigest()[:6]
            rel = (
                f"inbox/email/{received}-{slugify(subject, limit=60)}-{digest}.md"
            )
            meta = {
                "type": "email",
                "message_id": message_id,
                "from": _header(message, "From"),
                "to": _header(message, "To"),
                "subject": subject,
                "date": received,
                "tags": ["email", "inbox"],
            }
            front = yaml.safe_dump(
                meta, allow_unicode=True, sort_keys=False
            ).rstrip()
            body = _body(message).strip() or "(no text body)"
            write_note(cfg, rel, f"---\n{front}\n---\n{body}\n")
            email_store.mark(conn, message_id, rel, subject, received)
            conn.commit()
            imported += 1
    except imaplib.IMAP4.error as exc:
        raise EngramError(f"imap error: {exc}") from exc
    finally:
        conn.close()
        with contextlib.suppress(imaplib.IMAP4.error):
            box.logout()
    return {"checked": checked, "imported": imported, "skipped": skipped}
