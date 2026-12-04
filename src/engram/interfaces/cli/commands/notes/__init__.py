"""Commands about individual notes, grouped by the domain they touch."""

from __future__ import annotations

from .capture import _cmd_add, _cmd_triage
from .history import _cmd_history, _cmd_restore, _cmd_rm, _cmd_trash
from .links import _cmd_links
from .memory import (
    _cmd_confirm,
    _cmd_entities,
    _cmd_forget,
    _cmd_memory,
    _cmd_recall,
    _cmd_remember,
    _cmd_why,
)
from .properties import _cmd_notes, _cmd_properties
from .proposals import _cmd_proposals, _cmd_propose

__all__ = [
    "_cmd_add",
    "_cmd_triage",
    "_cmd_forget",
    "_cmd_confirm",
    "_cmd_memory",
    "_cmd_recall",
    "_cmd_remember",
    "_cmd_why",
    "_cmd_entities",
    "_cmd_links",
    "_cmd_history",
    "_cmd_restore",
    "_cmd_rm",
    "_cmd_trash",
    "_cmd_propose",
    "_cmd_proposals",
    "_cmd_properties",
    "_cmd_notes",
]
