"""The single registry of settings, aggregated from the domain groups.

CLI, API and GUI read this list. Labels and help are primary copy: keep them
free of implementation words (see docs/gui.md for the dictionary).
"""

from __future__ import annotations

from .groups.answers import ANSWERS_SETTINGS
from .groups.appearance import APPEARANCE_SETTINGS
from .groups.email import EMAIL_SETTINGS
from .groups.meaning import MEANING_SETTINGS
from .groups.memory import MEMORY_SETTINGS
from .groups.notes import NOTES_SETTINGS
from .groups.notifications import NOTIFICATIONS_SETTINGS
from .groups.privacy import PRIVACY_SETTINGS
from .groups.search import SEARCH_SETTINGS
from .groups.server import SERVER_SETTINGS
from .types import Setting

SETTINGS_VERSION = 1
SETTINGS_FILE = "settings.toml"

GROUPS = (
    "Appearance",
    "Search",
    "Answers",
    "Notes and indexing",
    "Memory",
    "Reminders",
    "Email",
    "Privacy",
    "Server",
    "How meaning is compared",
)

SETTINGS: tuple[Setting, ...] = (
    *APPEARANCE_SETTINGS,
    *SEARCH_SETTINGS,
    *ANSWERS_SETTINGS,
    *NOTES_SETTINGS,
    *MEMORY_SETTINGS,
    *NOTIFICATIONS_SETTINGS,
    *EMAIL_SETTINGS,
    *PRIVACY_SETTINGS,
    *SERVER_SETTINGS,
    *MEANING_SETTINGS,
)

BY_KEY = {setting.key: setting for setting in SETTINGS}
BY_FIELD = {setting.field: setting for setting in SETTINGS}
SECRET_KEYS = {setting.key for setting in SETTINGS if setting.secret}
RESTART_FIELDS = {setting.field for setting in SETTINGS if setting.restart}
