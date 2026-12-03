"""Settings, health, connection and impact models and their request bodies."""

from __future__ import annotations

from typing import Any, Literal

from .common import Body, Model
from .search import EventRef

# -------------------------------------------------------------- settings
SettingValue = str | int | float | bool | None


class SettingItem(Model):
    key: str
    label: str
    help: str
    group: str
    level: Literal["simple", "advanced"]
    kind: Literal[
        "bool",
        "choice",
        "float",
        "int",
        "nullable_float",
        "path",
        "secret",
        "text",
        "time",
    ]
    value: SettingValue = None
    default: SettingValue = None
    choices: list[str]
    minimum: float | None = None
    maximum: float | None = None
    unit: str
    restart: bool
    secret: bool
    is_set: bool
    source: Literal["default", "file", "environment"]
    locked: bool
    impact: str


class SettingsResponse(Model):
    settings: list[SettingItem]
    groups: list[str]
    file: str
    version: int


class SettingsUpdateResponse(Model):
    changes: dict[str, dict[str, Any]]
    settings: list[SettingItem]
    file: str | None = None
    surface: str | None = None


class SettingsResetResponse(Model):
    key: str
    removed: bool
    settings: list[SettingItem]


class SettingsResetAllResponse(Model):
    reset: bool
    backup: str | None = None


class SettingsExportResponse(Model):
    text: str
    file: str


class SettingsImpactItem(Model):
    key: str
    label: str
    message: str


class SettingsImpactResponse(Model):
    items: list[SettingsImpactItem]


class ConnectionResponse(Model):
    ok: bool
    message: str


class Health(Model):
    files: int
    passages: int
    last_changed: str
    answer_model: str
    answer_local: bool
    last_event: EventRef | None = None
    settings_file: str
    sentence: str


# ------------------------------------------------------------- requests
class SettingsUpdateRequest(Body):
    values: dict[str, Any] | None = None
    surface: str = "web"


class SettingsResetRequest(Body):
    key: str = ""


class SettingsResetAllRequest(Body):
    confirm: bool = False


class SettingsImportRequest(Body):
    text: str = ""


class SettingsTestRequest(Body):
    service: str = "answers"


__all__ = [
    "ConnectionResponse",
    "Health",
    "SettingItem",
    "SettingValue",
    "SettingsExportResponse",
    "SettingsImpactItem",
    "SettingsImpactResponse",
    "SettingsImportRequest",
    "SettingsResetAllRequest",
    "SettingsResetAllResponse",
    "SettingsResetRequest",
    "SettingsResetResponse",
    "SettingsResponse",
    "SettingsTestRequest",
    "SettingsUpdateRequest",
    "SettingsUpdateResponse",
]
