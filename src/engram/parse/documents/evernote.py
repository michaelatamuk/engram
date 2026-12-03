"""Read an Evernote ``.enex`` export.

ENEX is XML with one ``<note>`` per note; the body is ENML, which is HTML with
a small allowed subset. We keep the text, the tags and the title.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path


def parse(path: Path) -> list[dict]:
    root = ET.parse(path).getroot()
    notes: list[dict] = []

    for node in root.findall("note"):
        notes.append(
            {
                "title": (node.findtext("title") or "Untitled").strip(),
                "content": node.findtext("content") or "",
                "tags": [
                    tag.text.strip()
                    for tag in node.findall("tag")
                    if tag.text and tag.text.strip()
                ],
                "created": (node.findtext("created") or "").strip(),
            }
        )

    return notes
