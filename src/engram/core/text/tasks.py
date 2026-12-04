"""Open tasks written as markdown checkboxes: `- [ ] do the thing`."""

from __future__ import annotations

import calendar
import re
from datetime import date, timedelta

_TASK = re.compile(
    r"^(?P<prefix>\s*[-*+]\s+\[)(?P<state>[ xX])(?P<middle>\]\s+)"
    r"(?P<text>.+?)\s*$"
)
_META = re.compile(r"\s+@(?P<kind>due|repeat)\((?P<value>[^)]+)\)\s*$")
_PERIODS = ("day", "week", "month")


def _valid_due(value: str) -> bool:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _split_meta(value: str) -> tuple[str, str, str]:
    text = value.strip()
    due = ""
    repeat = ""
    while True:
        match = _META.search(text)
        if not match:
            break
        kind = match.group("kind")
        raw = match.group("value").strip()
        if kind == "due":
            if not _valid_due(raw):
                break
            due = raw
        else:
            if raw not in _PERIODS:
                break
            repeat = raw
        text = text[: match.start()].strip()
    return text, due, repeat


def task_parts(line: str) -> tuple[bool, str, str, str] | None:
    """Done state, text, due and repeat for one checkbox line."""
    match = _TASK.match(line)
    if not match:
        return None
    text, due, repeat = _split_meta(match.group("text"))
    return match.group("state").lower() == "x", text, due, repeat


def open_tasks(markdown: str) -> list[str]:
    return [text for text, _, _ in open_tasks_with_meta(markdown)]


def open_tasks_with_due(markdown: str) -> list[tuple[str, str]]:
    return [(text, due) for text, due, _ in open_tasks_with_meta(markdown)]


def open_tasks_with_meta(markdown: str) -> list[tuple[str, str, str]]:
    tasks: list[tuple[str, str, str]] = []
    for line in markdown.splitlines():
        parts = task_parts(line)
        if parts and not parts[0]:
            tasks.append((parts[1], parts[2], parts[3]))
    return tasks


def all_tasks(markdown: str) -> list[tuple[bool, str]]:
    tasks: list[tuple[bool, str]] = []
    for line in markdown.splitlines():
        parts = task_parts(line)
        if parts:
            tasks.append((parts[0], parts[1]))
    return tasks


def rewrite_task(
    line: str,
    *,
    done: bool,
    due: str = "",
    repeat: str = "",
) -> str:
    """Rebuild a checkbox line, preserving indentation and marker."""
    match = _TASK.match(line)
    if not match:
        raise ValueError("not a checkbox line")
    state = "x" if done else " "
    body = _split_meta(match.group("text"))[0]
    if due:
        body += f" @due({due})"
    if repeat:
        body += f" @repeat({repeat})"
    return f"{match.group('prefix')}{state}{match.group('middle')}{body}"


def next_due(due: str, repeat: str, today: date) -> str:
    """The next occurrence after completing a repeating task."""
    if repeat not in _PERIODS:
        raise ValueError("repeat must be day, week or month")
    try:
        base = date.fromisoformat(due) if due else today
    except ValueError:
        base = today
    if base < today:
        base = today
    if repeat == "day":
        return (base + timedelta(days=1)).isoformat()
    if repeat == "week":
        return (base + timedelta(days=7)).isoformat()
    month = base.month + 1
    year = base.year
    if month > 12:
        month = 1
        year += 1
    day = min(base.day, calendar.monthrange(year, month)[1])
    return date(year, month, day).isoformat()
