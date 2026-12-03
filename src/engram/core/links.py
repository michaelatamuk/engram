"""Wikilinks: `[[note]]`, `[[note#heading]]`, `[[note|alias]]`."""

from __future__ import annotations

import re
from dataclasses import dataclass

_LINK = re.compile(r"\[\[([^\]|#]+)(?:#([^\]|]+))?(?:\|([^\]]+))?\]\]")


@dataclass(frozen=True, slots=True)
class Link:
    target: str
    anchor: str | None = None
    alias: str | None = None


def normalise(target: str) -> str:
    """Comparison key: path separators, extension and case do not matter."""
    value = target.strip().replace("\\", "/")
    if value.lower().endswith(".md"):
        value = value[:-3]
    return value.lower()


def parse(text: str) -> list[Link]:
    links: list[Link] = []
    seen: set[tuple[str, str, str]] = set()

    for match in _LINK.finditer(text):
        if match.start() > 0 and text[match.start() - 1] == "!":
            continue
        target = match.group(1).strip()
        if not target:
            continue
        anchor = (match.group(2) or "").strip()
        alias = (match.group(3) or "").strip()
        key = (normalise(target), anchor, alias)
        if key in seen:
            continue
        seen.add(key)
        links.append(
            Link(target=target, anchor=anchor or None, alias=alias or None)
        )

    return links
