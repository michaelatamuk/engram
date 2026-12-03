"""The single registry of settings, split by domain.

CLI, API and GUI read this package. The public names are the same ones the
old flat ``engram.settings_registry`` module exposed.
"""

from __future__ import annotations

from .registry import (
    BY_FIELD,
    BY_KEY,
    GROUPS,
    RESTART_FIELDS,
    SECRET_KEYS,
    SETTINGS,
    SETTINGS_FILE,
    SETTINGS_VERSION,
    backup,
    describe,
    dump,
    file_values,
    parse_document,
    parse_value,
    read_file,
    remove,
    resolve,
    settings_file,
    write,
)
from .types import Setting, SettingError

__all__ = [
    "BY_FIELD",
    "BY_KEY",
    "GROUPS",
    "RESTART_FIELDS",
    "SECRET_KEYS",
    "SETTINGS",
    "SETTINGS_FILE",
    "SETTINGS_VERSION",
    "Setting",
    "SettingError",
    "backup",
    "describe",
    "dump",
    "file_values",
    "parse_document",
    "parse_value",
    "read_file",
    "remove",
    "resolve",
    "settings_file",
    "write",
]
