"""The setting value object shared by the registry and its groups."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from dataclasses import field as dc_field
from pathlib import Path
from typing import Any

from ...core.errors import EngramError


class SettingError(EngramError):
    """A setting name or value a person can fix."""


@dataclass(frozen=True, slots=True)
class Setting:
    key: str
    field: str
    label: str
    help: str
    group: str
    level: str = "simple"
    kind: str = "text"
    default: Any = ""
    env: str = ""
    choices: tuple[str, ...] = ()
    minimum: float | None = None
    maximum: float | None = None
    restart: bool = False
    secret: bool = False
    hot: bool = True
    unit: str = ""
    impact: str = ""
    default_factory: Callable[[Path], Any] | None = dc_field(default=None, repr=False)

    def default_value(self, home: Path) -> Any:
        if self.default_factory is not None:
            return self.default_factory(home)
        return self.default


def _home_path(name: str) -> Callable[[Path], Path]:
    return lambda home: home / name
