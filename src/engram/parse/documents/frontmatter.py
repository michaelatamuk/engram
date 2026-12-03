"""YAML front matter: parse it, normalise the fields we index."""

from __future__ import annotations

import re

import yaml

_FRONT = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?", re.S)


def split(text: str) -> tuple[dict, str]:
    """Return (metadata, body). Bad YAML degrades to empty metadata."""
    text = text.lstrip("\ufeff")  # Windows editors like to add a BOM
    match = _FRONT.match(text)
    if not match:
        return {}, text

    body = text[match.end():]
    try:
        meta = yaml.safe_load(match.group(1))
    except yaml.YAMLError:
        return {}, body
    return (meta if isinstance(meta, dict) else {}), body


def tags_of(meta: dict) -> tuple[str, ...]:
    """Accept a list or a comma-separated string; normalise to lowercase."""
    raw = meta.get("tags") or meta.get("tag") or []
    if isinstance(raw, str):
        raw = [part.strip() for part in raw.split(",")]

    tags: list[str] = []
    for value in raw:
        if not isinstance(value, str):
            continue
        tag = value.strip().lower().lstrip("#")
        if tag and tag not in tags:
            tags.append(tag)
    return tuple(tags)
