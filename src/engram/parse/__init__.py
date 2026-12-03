"""Markdown and other document formats: bytes -> text plus metadata."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .documents import evernote, frontmatter, html, markdown, pdf
from .sources import url

MARKDOWN_SUFFIXES = {".md", ".markdown", ".txt"}
HTML_SUFFIXES = {".html", ".htm"}
SUPPORTED = MARKDOWN_SUFFIXES | HTML_SUFFIXES | {".pdf"}

__all__ = [
    "Document",
    "SUPPORTED",
    "evernote",
    "frontmatter",
    "html",
    "markdown",
    "pdf",
    "read_document",
    "url",
]

split_frontmatter = frontmatter.split
tags_of = frontmatter.tags_of


@dataclass(frozen=True, slots=True)
class Document:
    text: str
    tags: tuple[str, ...] = ()
    created: str | None = None
    meta: dict = field(default_factory=dict)


def read_document(path: Path) -> Document:
    suffix = path.suffix.lower()

    if suffix in MARKDOWN_SUFFIXES:
        meta, body = split_frontmatter(markdown.read(path))
        created = meta.get("created") or meta.get("date")
        return Document(
            text=body,
            tags=tags_of(meta),
            created=str(created) if created else None,
            meta=meta,
        )

    if suffix == ".pdf":
        return Document(text=pdf.read(path))

    if suffix in HTML_SUFFIXES:
        return Document(text=html.read(path))

    return Document(text="")
