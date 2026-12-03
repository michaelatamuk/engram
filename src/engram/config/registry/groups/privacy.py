"""Privacy settings."""

from __future__ import annotations

from ..types import Setting

PRIVACY_SETTINGS: tuple[Setting, ...] = (
    Setting(
        key="privacy.link_graph",
        field="graph",
        label="Show the link graph",
        help="Draw links between notes. Turn off on very large vaults.",
        group="Privacy",
        kind="bool",
        default=True,
        env="ENGRAM_GRAPH",
    ),
    Setting(
        key="privacy.telegram_token",
        field="telegram_token",
        label="Telegram bot token",
        help="Lets you capture notes from a Telegram chat.",
        group="Privacy",
        level="advanced",
        kind="secret",
        default="",
        env="ENGRAM_TELEGRAM_TOKEN",
        secret=True,
    ),
    Setting(
        key="privacy.offline_app",
        field="pwa",
        label="Install as an app",
        help="Allow the browser to keep a small offline shell.",
        group="Privacy",
        level="advanced",
        kind="bool",
        default=True,
        env="ENGRAM_PWA",
    ),
)
