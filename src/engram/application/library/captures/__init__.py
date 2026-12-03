"""Capture text, uploads, attachments, URLs and audio into the vault."""

from __future__ import annotations

from .audio import AUDIO_SUFFIXES, import_audio, import_audio_data
from .capture import _front_matter, add_capture, triage
from .uploads import (
    ATTACHMENT_LIMIT,
    ATTACHMENT_SUFFIXES,
    NOTE_SUFFIXES,
    NOTE_UPLOAD_LIMIT,
    _unique_note_path,
    attachment_file,
    safe_filename,
    save_attachment,
    upload_note,
)
from .web import capture_url

__all__ = [
    "ATTACHMENT_LIMIT",
    "ATTACHMENT_SUFFIXES",
    "AUDIO_SUFFIXES",
    "NOTE_SUFFIXES",
    "NOTE_UPLOAD_LIMIT",
    "_front_matter",
    "_unique_note_path",
    "add_capture",
    "attachment_file",
    "capture_url",
    "import_audio",
    "import_audio_data",
    "safe_filename",
    "save_attachment",
    "triage",
    "upload_note",
]
