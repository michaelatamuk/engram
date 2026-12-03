"""Notes: paths, the write path, lifecycle, tags, bulk edits and properties."""

from __future__ import annotations

from .bulk import _remember_undo, bulk_notes, undo_bulk
from .lifecycle import delete_note, history, rename_note, restore_revision, trashed, undelete
from .paths import resolve_note
from .properties import set_property
from .tags import set_tags, tags
from .write import write_note

__all__ = [
    "_remember_undo",
    "bulk_notes",
    "delete_note",
    "history",
    "rename_note",
    "resolve_note",
    "restore_revision",
    "set_property",
    "set_tags",
    "tags",
    "trashed",
    "undelete",
    "undo_bulk",
    "write_note",
]
