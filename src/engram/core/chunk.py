"""Markdown -> chunks, split on headings and then on size.

Heading-aware splitting matters more than the exact chunk size: a chunk that
carries its section path ("Deploy > Rollback") retrieves far better than an
anonymous 512-token window.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_FRONT_MATTER = re.compile(r"\A---\r?\n.*?\r?\n---\r?\n", re.S)

SEPARATOR = " \u203a "


@dataclass(frozen=True, slots=True)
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
        heading = SEPARATOR.join(stack[k] for k in sorted(stack))
        buf = []

    body = "\n".join(buf).strip()
    if body:
        yield heading, body


def windows(text: str, size: int, overlap: int):
    if len(text) <= size:
        yield text
        return

    # A nonsensical overlap must not turn into a one-character step.
    if overlap < 0 or overlap >= size:
        overlap = 0

    step = size - overlap
    for start in range(0, len(text), step):
        piece = text[start : start + size]
        if piece.strip():
            yield piece
        if start + size >= len(text):
            break


def split(md: str, size: int = 1200, overlap: int = 200) -> list[Chunk]:
    """Split markdown into embeddable chunks, each carrying its heading path."""
    chunks: list[Chunk] = []
    for heading, body in _sections(md):
        for window in windows(body, size, overlap):
            text = f"{heading}\n\n{window}" if heading else window
            chunks.append(Chunk(heading=heading, text=text))
    return chunks
