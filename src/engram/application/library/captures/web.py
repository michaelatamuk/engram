"""Capture a web page as readable text."""

from __future__ import annotations

from ....config import Settings
from ....parse import url as url_reader
from .capture import add_capture


def capture_url(cfg: Settings, url: str, tags: tuple[str, ...] = ()) -> dict:
    """Fetch a page (SSRF-guarded) and capture its readable text."""
    title, text = url_reader.fetch(url)
    return add_capture(cfg, text, source=url, tags=tags, title=title)
