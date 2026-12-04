"""EML messages and mbox threads become notes."""

from __future__ import annotations

import mailbox
from email import policy
from email.parser import BytesParser
from pathlib import Path

from ....config import Settings
from ...content.notes.write import write_note
from .common import note, path_for


def import_mbox(cfg: Settings, path: Path) -> dict:
    """Turn an .mbox thread into one note with its messages in order."""
    try:
        box = mailbox.mbox(str(path), create=False)
    except (OSError, mailbox.Error) as exc:
        raise RuntimeError(f"cannot read the mailbox: {exc}") from exc

    messages: list[dict[str, str]] = []
    subject = ""
    try:
        for raw in box:
            message = BytesParser(policy=policy.default).parsebytes(
                raw.as_bytes()
            )
            subject = subject or str(message.get("Subject") or "").strip()
            body = message.get_body(preferencelist=("plain",))
            text = body.get_content() if body is not None else ""
            if not isinstance(text, str):
                text = str(text)
            messages.append(
                {
                    "from": str(message.get("From") or "").strip(),
                    "date": str(message.get("Date") or "").strip(),
                    "text": text.strip(),
                }
            )
    finally:
        box.close()

    if not messages:
        raise RuntimeError("no messages found in the mailbox")
    title = subject or path.stem or "Email thread"
    lines = [f"# {title}", ""]
    for entry in messages:
        header = " · ".join(
            part for part in (entry["date"], entry["from"]) if part
        )
        lines.append(f"## {header or 'Message'}")
        lines.append(entry["text"] or "_(no plain-text body)_")
        lines.append("")
    front = {
        "title": title,
        "source_type": "email_thread",
        "tags": ["import", "email"],
    }
    rel = path_for("imported", title, path.read_bytes())
    write_note(cfg, rel, note(front, "\n".join(lines)))
    return {"imported": 1, "messages": len(messages)}


def import_email(cfg: Settings, path: Path) -> dict:
    """Turn an .eml message into a note with its headers and text body."""
    data = path.read_bytes()
    message = BytesParser(policy=policy.default).parsebytes(data)
    subject = str(message.get("Subject") or path.stem).strip()
    sender = str(message.get("From") or "").strip()
    recipient = str(message.get("To") or "").strip()
    date = str(message.get("Date") or "").strip()

    body = ""
    if message.is_multipart():
        for part in message.walk():
            if part.get_content_type() == "text/plain":
                body = part.get_content()
                break
    else:
        body = message.get_content()
    if not isinstance(body, str):
        body = str(body)
    if not body.strip():
        body = "_(no plain-text body)_"

    lines = [f"# {subject}", ""]
    if sender:
        lines.append(f"**From:** {sender}  ")
    if recipient:
        lines.append(f"**To:** {recipient}  ")
    if date:
        lines.append(f"**Date:** {date}")
    lines.append("")
    lines.append(body.strip())
    front = {
        "title": subject,
        "source_type": "email",
        "from": sender,
        "to": recipient,
        "date": date,
        "tags": ["import", "email"],
    }
    rel = path_for("imported", subject, data)
    write_note(cfg, rel, note(front, "\n".join(lines)))
    return {"imported": 1}
