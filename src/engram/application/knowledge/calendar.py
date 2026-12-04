"""iCalendar export for due tasks and annual memory reminders."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime
from pathlib import Path

from ...config import Settings
from ...core import tasks as core_tasks
from ...parse import read_document
from ...store.sqlite import catalog as catalog_store

_REMIND = re.compile(r"^(\d{2})-(\d{2})$")
_RRULE = {"day": "FREQ=DAILY", "week": "FREQ=WEEKLY", "month": "FREQ=MONTHLY"}


def _escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _uid(kind: str, path: str, summary: str, date: str) -> str:
    raw = f"{kind}:{path}:{summary}:{date}".encode()
    return hashlib.sha256(raw).hexdigest()[:24] + "@engram"


def _next_annual(remind: str, now: datetime) -> str | None:
    match = _REMIND.match(remind.strip())
    if not match:
        return None
    month, day = int(match.group(1)), int(match.group(2))
    for year in (now.year, now.year + 1):
        try:
            when = datetime(year, month, day, tzinfo=UTC)
        except ValueError:
            continue
        if when.date() >= now.date():
            return when.date().isoformat()
    return None


def _ical_stamp(value: str) -> str:
    raw = value.strip().replace(" ", "T")
    if "T" not in raw:
        return ""
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return ""
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(UTC)
        return parsed.strftime("%Y%m%dT%H%M%S") + "Z"
    return parsed.strftime("%Y%m%dT%H%M%S")


def events(conn, cfg: Settings, now: datetime | None = None) -> list[dict]:
    now = now or datetime.now(UTC)
    found: list[dict] = []
    for row in catalog_store.all_files(conn):
        path = row["path"]
        try:
            document = read_document(cfg.vault / path)
        except OSError:
            continue
        for task, due, repeat in core_tasks.open_tasks_with_meta(document.text):
            if due:
                found.append(
                    {
                        "kind": "task",
                        "path": path,
                        "summary": task,
                        "date": due,
                        "repeat": repeat,
                    }
                )
        if str(document.meta.get("type") or "") == "meeting":
            if str(document.meta.get("status") or "").lower() == "cancelled":
                continue
            start = str(document.meta.get("start") or "").strip()
            if start:
                found.append(
                    {
                        "kind": "meeting",
                        "path": path,
                        "summary": str(
                            document.meta.get("summary") or Path(path).stem
                        ),
                        "date": start[:10],
                        "start": start,
                        "end": str(document.meta.get("end") or ""),
                        "rrule": str(document.meta.get("rrule") or ""),
                        "location": str(document.meta.get("location") or ""),
                        "remind_minutes": cfg.meeting_reminder_minutes,
                    }
                )
        if not path.startswith("memory/"):
            continue
        remind = str(document.meta.get("remind") or "").strip()
        expires = str(document.meta.get("expires") or "").strip()
        if expires and expires < now.date().isoformat():
            continue
        when = _next_annual(remind, now) if remind else None
        if when:
            title = str(document.meta.get("title") or "").strip()
            summary = title or (document.text.strip().splitlines() or [""])[0]
            found.append(
                {
                    "kind": "memory",
                    "path": path,
                    "summary": summary[:120] or Path(path).stem,
                    "date": when,
                }
            )
    found.sort(key=lambda item: (item["date"], item["summary"]))
    return found


def render(events: list[dict], now: datetime | None = None) -> str:
    stamp = (now or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//engram//calendar//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:engram",
    ]
    for item in events:
        date = str(item["date"]).replace("-", "")
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{_uid(item['kind'], item['path'], item['summary'], item['date'])}",
                f"DTSTAMP:{stamp}",
            ]
        )
        start = _ical_stamp(str(item.get("start") or ""))
        if start:
            lines.append(f"DTSTART:{start}")
            end = _ical_stamp(str(item.get("end") or ""))
            if end:
                lines.append(f"DTEND:{end}")
        else:
            lines.append(f"DTSTART;VALUE=DATE:{date}")
        rule = str(item.get("rrule") or "") or _RRULE.get(
            str(item.get("repeat") or ""), ""
        )
        if rule:
            lines.append(f"RRULE:{rule}")
        lines.append(f"SUMMARY:{_escape(str(item['summary']))}")
        location = str(item.get("location") or "").strip()
        if location:
            lines.append(f"LOCATION:{_escape(location)}")
        lines.append(f"DESCRIPTION:{_escape(str(item['path']))}")
        minutes = int(item.get("remind_minutes") or 0)
        if start and item["kind"] == "meeting" and minutes > 0:
            lines.extend(
                [
                    "BEGIN:VALARM",
                    f"TRIGGER:-PT{minutes}M",
                    "ACTION:DISPLAY",
                    f"DESCRIPTION:Reminder: {_escape(str(item['summary']))}",
                    "END:VALARM",
                ]
            )
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def calendar_ics(conn, cfg: Settings, now: datetime | None = None) -> str:
    return render(events(conn, cfg, now), now)
