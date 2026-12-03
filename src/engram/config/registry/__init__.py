"""The single registry of settings, split by responsibility.

CLI, API and GUI read this package. ``config.registry`` re-exports the public
names that older flat settings modules exposed.
"""

from __future__ import annotations

from .describe import describe
from .registry import (
    BY_FIELD,
    BY_KEY,
    GROUPS,
    RESTART_FIELDS,
    SECRET_KEYS,
    SETTINGS,
    SETTINGS_FILE,
    SETTINGS_VERSION,
)
from .types import Setting, SettingError
from .values import (
    file_values,
    parse_document,
    parse_value,
    read_file,
    resolve,
    settings_file,
)
from .write import backup, dump, remove, write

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
