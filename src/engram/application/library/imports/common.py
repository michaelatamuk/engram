"""Shared helpers for single-file source imports."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime

import yaml

from ....core.text.slug import slugify


def stamp() -> str:
    return datetime.now(UTC).astimezone().isoformat(timespec="seconds")


def path_for(folder: str, title: str, data: bytes) -> str:
    digest = hashlib.sha256(data).hexdigest()[:8]
    return f"{folder}/{datetime.now(UTC).date().isoformat()}-{slugify(title)}-{digest}.md"


def note(front: dict, body: str) -> str:
    header = yaml.safe_dump(front, allow_unicode=True, sort_keys=False).rstrip()
    return f"---\n{header}\n---\n{body.strip()}\n"
