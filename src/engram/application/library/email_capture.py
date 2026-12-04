"""Pull mail from IMAP into the inbox as markdown notes."""

from __future__ import annotations

import contextlib
import hashlib
import imaplib
import re
from datetime import datetime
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
from ...parse import frontmatter
from ...store import sqlite
from ...store.sqlite import email as email_store
from ..clock import now
from ..content.notes.paths import resolve_note
from ..content.notes.write import write_note
from .captures.uploads import save_attachment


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


def _unfold(text: str) -> list[str]:
    lines: list[str] = []
    for line in text.replace("\r\n", "\n").splitlines():
        if line.startswith((" ", "\t")) and lines:
            lines[-1] += line[1:]
        else:
            lines.append(line)
    return lines


def _ics_value(value: str) -> str:
    return (
        value.replace("\\n", "\n")
        .replace("\\,", ",")
        .replace("\\;", ";")
        .strip()
    )


def _ics_date(value: str) -> str:
    raw = value.strip()
    if "T" not in raw:
        try:
            return datetime.strptime(raw[:8], "%Y%m%d").date().isoformat()
        except ValueError:
            return raw
    suffix = "Z" if raw.endswith("Z") else ""
    try:
        parsed = datetime.strptime(raw.rstrip("Z")[:15], "%Y%m%dT%H%M%S")
    except ValueError:
        return raw
    return parsed.isoformat(timespec="seconds") + suffix


def ics_events(text: str) -> list[dict]:
    """Parse the fields engram needs from VEVENT blocks."""
    events: list[dict] = []
    current: dict | None = None
    attendees: list[str] = []
    for line in _unfold(text):
        if line == "BEGIN:VEVENT":
            current = {}
            attendees = []
            continue
        if line == "END:VEVENT" and current is not None:
            current["ATTENDEE"] = attendees
            events.append(current)
            current = None
            continue
        if current is None or ":" not in line:
            continue
        name, value = line.split(":", 1)
        key = name.split(";", 1)[0].upper()
        if key in {
            "SUMMARY",
            "DTSTART",
            "DTEND",
            "LOCATION",
            "ORGANIZER",
            "UID",
            "DESCRIPTION",
            "STATUS",
            "SEQUENCE",
            "RRULE",
        }:
            current[key] = _ics_value(value)
        elif key == "ATTENDEE":
            attendees.append(_ics_value(value).removeprefix("mailto:"))
    return events


def _calendar_parts(message: Message) -> list[str]:
    parts = message.walk() if message.is_multipart() else [message]
    found: list[str] = []
    for item in parts:
        part: Any = item
        filename = str(part.get_filename() or "").lower()
        if part.get_content_type() != "text/calendar" and not filename.endswith(
            ".ics"
        ):
            continue
        try:
            found.append(str(part.get_content()))
        except (LookupError, UnicodeDecodeError):
            payload = part.get_payload(decode=True) or b""
            found.append(payload.decode("utf-8", "replace"))
    return found


def _attachments(message: Message):
    parts = message.walk() if message.is_multipart() else [message]
    for item in parts:
        part: Any = item
        filename = str(part.get_filename() or "").strip()
        if not filename or filename.lower().endswith(".ics"):
            continue
        payload = part.get_payload(decode=True) or b""
        if payload:
            yield filename, payload


def _save_attachments(
    cfg: Settings, message: Message, body: str
) -> tuple[str, int]:
    links: list[str] = []
    for filename, payload in _attachments(message):
        try:
            saved = save_attachment(cfg, filename, payload)
        except EngramError:
            continue
        links.append(f"- [{filename}]({saved['path']})")
    if links:
        body += "\n\n## Attachments\n\n" + "\n".join(links)
    return body, len(links)


_ACTION = re.compile(
    r"^\s*(?:[-*]\s*\[ \]\s*|(?:action(?: item)?s?|todo|next steps?)"
    r"\s*[:\-]\s*)(?P<text>.+?)\s*$",
    re.IGNORECASE,
)


def _actions(description: str) -> list[str]:
    found: list[str] = []
    for line in description.splitlines():
        match = _ACTION.match(line)
        if match and match.group("text") not in found:
            found.append(match.group("text"))
    return found


def _write_meeting(
    cfg: Settings, event: dict, message_id: str
) -> str | None:
    summary = str(event.get("SUMMARY") or "").strip()
    start = _ics_date(str(event.get("DTSTART") or ""))
    if not summary and not start:
        return None
    title = summary or "Meeting"
    uid = str(event.get("UID") or message_id)
    digest = hashlib.sha256(uid.encode()).hexdigest()[:8]
    rel = f"inbox/meetings/{slugify(title, limit=60)}-{digest}.md"
    status = str(event.get("STATUS") or "CONFIRMED").upper()
    cancelled = status == "CANCELLED"
    try:
        sequence = int(str(event.get("SEQUENCE") or "0"))
    except ValueError:
        sequence = 0
    target = resolve_note(cfg, rel)
    if target.is_file():
        previous, _ = frontmatter.split(
            target.read_text(encoding="utf-8", errors="replace")
        )
        try:
            if sequence < int(previous.get("sequence") or 0):
                return None
        except ValueError:
            pass
    attendees = list(event.get("ATTENDEE") or [])
    organizer = str(event.get("ORGANIZER") or "").removeprefix("mailto:")
    description = str(event.get("DESCRIPTION") or "").strip()
    actions = _actions(description)
    meta = {
        "type": "meeting",
        "meeting_uid": uid,
        "message_id": message_id,
        "summary": title,
        "status": status.lower(),
        "sequence": sequence,
        "rrule": str(event.get("RRULE") or ""),
        "start": start,
        "end": _ics_date(str(event.get("DTEND") or "")),
        "organizer": organizer,
        "attendees": attendees,
        "location": str(event.get("LOCATION") or "").strip(),
        "tags": ["meeting", "inbox"]
        + (["cancelled"] if cancelled else []),
    }
    body = f"# {title}\n\n"
    if cancelled:
        body += "**Cancelled.**\n\n"
    if organizer:
        body += f"Organizer: {organizer}\n\n"
    if attendees:
        body += f"Attendees: {', '.join(attendees)}\n\n"
    if description:
        body += description + "\n\n"
    if actions:
        body += "## Action items\n\n"
        body += "\n".join(f"- [ ] {item}" for item in actions)
        body += "\n"
    front = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False).rstrip()
    write_note(cfg, rel, f"---\n{front}\n---\n{body}")
    return rel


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
    meetings = 0
    attachments = 0
    conn = sqlite.connect(cfg.db_path)
    try:
        typ, _ = box.select(f'"{cfg.imap_folder}"', readonly=True)
        if typ != "OK":
            raise EngramError(f"cannot open imap folder {cfg.imap_folder!r}")
        typ, data = box.search(None, "ALL")
        if typ != "OK" or not data or not data[0]:
            return {
                "checked": 0,
                "imported": 0,
                "skipped": 0,
                "meetings": 0,
                "attachments": 0,
            }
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
            body, attached = _save_attachments(cfg, message, body)
            attachments += attached
            write_note(cfg, rel, f"---\n{front}\n---\n{body}\n")
            for calendar in _calendar_parts(message):
                for event in ics_events(calendar):
                    if _write_meeting(cfg, event, message_id):
                        meetings += 1
            email_store.mark(conn, message_id, rel, subject, received)
            conn.commit()
            imported += 1
    except imaplib.IMAP4.error as exc:
        raise EngramError(f"imap error: {exc}") from exc
    finally:
        conn.close()
        with contextlib.suppress(imaplib.IMAP4.error):
            box.logout()
    return {
        "checked": checked,
        "imported": imported,
        "skipped": skipped,
        "meetings": meetings,
        "attachments": attachments,
    }
