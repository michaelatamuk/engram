"""Markdown -> chunks, split on headings and then on size.

Heading-aware splitting matters more than the exact chunk size: a chunk that
carries its section path ("Deploy › Rollback") retrieves far better than an
anonymous 512-token window.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_FRONT_MATTER = re.compile(r"\A---\r?\n.*?\r?\n---\r?\n", re.S)


@dataclass(slots=True)
class Chunk:
    heading: str
    text: str


def strip_front_matter(text: str) -> str:
    return _FRONT_MATTER.sub("", text, count=1)


def _sections(md: str):
    stack: dict[int, str] = {}
    buf: list[str] = []
    heading = ""

    for line in md.splitlines():
        match = _HEADING.match(line)
        if not match:
            buf.append(line)
            continue

        body = "\n".join(buf).strip()
        if body:
            yield heading, body

        level = len(match.group(1))
        stack = {k: v for k, v in stack.items() if k < level}
        stack[level] = match.group(2).strip()
        heading = " \u203a ".join(stack[k] for k in sorted(stack))
        buf = []

    body = "\n".join(buf).strip()
    if body:
        yield heading, body


def _windows(text: str, size: int, overlap: int):
    if len(text) <= size:
        yield text
        return

    step = max(1, size - overlap)
    for start in range(0, len(text), step):
        piece = text[start : start + size]
        if piece.strip():
            yield piece
        if start + size >= len(text):
            break


def split(md: str, size: int, overlap: int) -> list[Chunk]:
    chunks: list[Chunk] = []
    for heading, body in _sections(md):
        for window in _windows(body, size, overlap):
            text = f"{heading}\n\n{window}" if heading else window
            chunks.append(Chunk(heading=heading, text=text))
    return chunks
