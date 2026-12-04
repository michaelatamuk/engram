"""Open tasks written as markdown checkboxes: `- [ ] do the thing`."""

from __future__ import annotations

import re
from datetime import datetime

_TASK = re.compile(r"^\s*[-*+]\s+\[(?P<state>[ xX])\]\s+(?P<text>.+?)\s*$")
_DUE = re.compile(r"\s*@due\((?P<date>\d{4}-\d{2}-\d{2})\)\s*$")


def _text_and_due(value: str) -> tuple[str, str]:
    match = _DUE.search(value)
    if not match:
        return value, ""
    try:
        datetime.strptime(match.group("date"), "%Y-%m-%d")
    except ValueError:
        return value, ""
    return value[: match.start()].strip(), match.group("date")


def open_tasks(markdown: str) -> list[str]:
    return [text for text, _ in open_tasks_with_due(markdown)]


def open_tasks_with_due(markdown: str) -> list[tuple[str, str]]:
    tasks: list[tuple[str, str]] = []
    for line in markdown.splitlines():
        match = _TASK.match(line)
        if match and match.group("state") == " ":
            tasks.append(_text_and_due(match.group("text")))
    return tasks


def all_tasks(markdown: str) -> list[tuple[bool, str]]:
    tasks: list[tuple[bool, str]] = []
    for line in markdown.splitlines():
        match = _TASK.match(line)
        if match:
            text, _ = _text_and_due(match.group("text"))
            tasks.append((match.group("state").lower() == "x", text))
    return tasks
