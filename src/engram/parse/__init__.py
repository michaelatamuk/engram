"""File -> plain text. One module per format; heavy parsers are optional."""

from __future__ import annotations

from pathlib import Path

from . import html, markdown, pdf

MARKDOWN_SUFFIXES = {".md", ".markdown", ".txt"}
HTML_SUFFIXES = {".html", ".htm"}
SUPPORTED = MARKDOWN_SUFFIXES | HTML_SUFFIXES | {".pdf"}


def read_file(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in MARKDOWN_SUFFIXES:
        return markdown.read(path)
    if suffix == ".pdf":
        return pdf.read(path)
    if suffix in HTML_SUFFIXES:
        return html.read(path)
    return ""
