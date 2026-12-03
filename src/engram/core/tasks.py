"""Open tasks written as markdown checkboxes: `- [ ] do the thing`."""

from __future__ import annotations

import re

_TASK = re.compile(r"^\s*[-*+]\s+\[(?P<state>[ xX])\]\s+(?P<text>.+?)\s*$")


def open_tasks(markdown: str) -> list[str]:
    tasks: list[str] = []
    for line in markdown.splitlines():
        match = _TASK.match(line)
        if match and match.group("state") == " ":
            tasks.append(match.group("text"))
    return tasks


def all_tasks(markdown: str) -> list[tuple[bool, str]]:
    tasks: list[tuple[bool, str]] = []
    for line in markdown.splitlines():
        match = _TASK.match(line)
        if match:
            tasks.append((match.group("state").lower() == "x", match.group("text")))
    return tasks
