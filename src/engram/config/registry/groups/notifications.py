"""Daily reminder notifications."""

from __future__ import annotations

from ..types import Setting

NOTIFICATIONS_SETTINGS: tuple[Setting, ...] = (
    Setting(
        key="notifications.daily",
        field="notify_daily",
        label="Daily reminders",
        help="Send overdue tasks and upcoming reminders over Telegram once a day.",
        group="Reminders",
        kind="bool",
        default=False,
        env="ENGRAM_NOTIFY",
        impact="Needs a Telegram bot token and chat below.",
    ),
    Setting(
        key="notifications.time",
        field="notify_time",
        label="Time of the daily reminder",
        help="Use 24-hour time, for example 09:00.",
        group="Reminders",
        level="advanced",
        kind="time",
        default="09:00",
        env="ENGRAM_NOTIFY_TIME",
    ),
    Setting(
        key="notifications.chat",
        field="telegram_chat",
        label="Telegram chat",
        help="A chat id or @channel that receives the reminder.",
        group="Reminders",
        level="advanced",
        kind="text",
        default="",
        env="ENGRAM_TELEGRAM_CHAT",
    ),
)
