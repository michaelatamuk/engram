"""Write the rendered digest into the vault."""

from __future__ import annotations

from ....config import Settings
from ...content.notes.write import write_note
from .build import DIGEST_DIR
from .render import render_digest


def write_digest(cfg: Settings, data: dict) -> dict:
    return write_note(cfg, f"{DIGEST_DIR}{data['date']}.md", render_digest(data))
