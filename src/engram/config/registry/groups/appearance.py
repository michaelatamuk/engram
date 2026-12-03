"""Appearance settings."""

from __future__ import annotations

from ..types import Setting

APPEARANCE_SETTINGS: tuple[Setting, ...] = (
    Setting(
        key="appearance.theme",
        field="theme",
        label="Theme",
        help="Light, dark, or follow the system.",
        group="Appearance",
        kind="choice",
        choices=("system", "light", "dark"),
        default="system",
        env="ENGRAM_THEME",
    ),
    Setting(
        key="appearance.text_size",
        field="text_size",
        label="Text size",
        help="Make notes and answers easier to read.",
        group="Appearance",
        kind="choice",
        choices=("small", "medium", "large"),
        default="medium",
        env="ENGRAM_TEXT_SIZE",
    ),
)
