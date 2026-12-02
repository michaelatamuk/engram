"""Markdown is the native format: read it, drop YAML front matter."""

from __future__ import annotations

from pathlib import Path

from ..core.chunk import strip_front_matter


def read(path: Path) -> str:
    return strip_front_matter(path.read_text(encoding="utf-8", errors="replace"))
