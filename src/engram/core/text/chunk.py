"""Markdown -> chunks, split on headings and on block boundaries.

Two rules matter more than the exact size: a chunk carries its section path,
and nothing is ever cut inside a fenced code block. Small blocks are packed
together so a section of one-line items does not become a pile of fragments.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_FRONT_MATTER = re.compile(r"\A---\r?\n.*?\r?\n---\r?\n", re.S)
_FENCE_PREFIXES = ("```", "~~~")

SEPARATOR = " \u203a "


@dataclass(frozen=True, slots=True)
class Chunk:
    heading: str
    text: str


def body_of(chunk: Chunk) -> str:
    """The chunk text without the heading prefix, for snippets and hashing."""
    if chunk.heading and chunk.text.startswith(chunk.heading):
        return chunk.text[len(chunk.heading):].lstrip()
    return chunk.text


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


def blocks(text: str) -> list[str]:
    """Paragraphs, list runs and whole fenced code blocks."""
    out: list[str] = []
    buf: list[str] = []
    fence: str | None = None

    for line in text.splitlines():
        stripped = line.strip()

        if fence is not None:
            buf.append(line)
            if stripped.startswith(fence):
                out.append("\n".join(buf))
                buf = []
                fence = None
            continue

        if stripped.startswith(_FENCE_PREFIXES):
            if buf:
                out.append("\n".join(buf))
                buf = []
            fence = stripped[:3]
            buf.append(line)
            continue

        if not stripped:
            if buf:
                out.append("\n".join(buf))
                buf = []
            continue

        buf.append(line)

    if buf:
        out.append("\n".join(buf))
    return out


def _is_fence(block: str) -> bool:
    return block.lstrip().startswith(_FENCE_PREFIXES)


def _split_fence(block: str, size: int):
    """Split a very large fenced block at line boundaries, keeping the fence."""
    lines = block.splitlines()
    opening = lines[0]
    closing = lines[-1] if _is_fence(lines[-1]) else ""
    body = lines[1:-1] if closing else lines[1:]
    if not body:
        yield block
        return
    budget = max(40, size - len(opening) - len(closing) - 2)
    chunks: list[list[str]] = []
    current: list[str] = []
    for line in body:
        candidate = "\n".join([*current, line])
        if current and len(candidate) > budget:
            chunks.append(current)
            current = [line]
        else:
            current.append(line)
    if current:
        chunks.append(current)
    for chunk in chunks:
        yield f"{opening}\n" + "\n".join(chunk) + f"\n{closing or opening[:3]}"


def _split_text(text: str, size: int, overlap: int):
    if overlap < 0 or overlap >= size:
        overlap = 0
    step = size - overlap
    for start in range(0, len(text), step):
        piece = text[start : start + size]
        if piece.strip():
            yield piece
        if start + size >= len(text):
            break


def windows(text: str, size: int, overlap: int):
    """Pack blocks up to `size`; hard-split only text, never code."""
    buffer = ""

    for block in blocks(text):
        candidate = f"{buffer}\n\n{block}" if buffer else block
        if len(candidate) <= size:
            buffer = candidate
            continue

        if buffer:
            yield buffer

        if _is_fence(block):
            if len(block) <= max(size * 4, 2000):
                buffer = block
            else:
                yield from _split_fence(block, size)
                buffer = ""
        elif len(block) <= size:
            buffer = block
        else:
            yield from _split_text(block, size, overlap)
            buffer = ""

    if buffer:
        yield buffer


def split(md: str, size: int = 1200, overlap: int = 200) -> list[Chunk]:
    """Split markdown into embeddable chunks, each carrying its heading path."""
    chunks: list[Chunk] = []
    for heading, body in _sections(md):
        for window in windows(body, size, overlap):
            text = f"{heading}\n\n{window}" if heading else window
            chunks.append(Chunk(heading=heading, text=text))
    return chunks
