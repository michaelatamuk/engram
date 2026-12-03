"""The Settings page data: every setting with its value, source and metadata."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .registry import SETTINGS
from .values import resolve


def describe(home: Path, reveal: bool = False) -> list[dict[str, Any]]:
    values, sources = resolve(home)
    out: list[dict[str, Any]] = []
    for setting in SETTINGS:
        value = values[setting.field]
        if setting.secret:
            shown = value if reveal else ("set" if value else "")
            output_value: Any = shown
        elif isinstance(value, Path):
            output_value = str(value)
        else:
            output_value = value

        out.append(
            {
                "key": setting.key,
                "label": setting.label,
                "help": setting.help,
                "group": setting.group,
                "level": setting.level,
                "kind": setting.kind,
                "value": output_value,
                "default": (
                    str(setting.default_value(home))
                    if isinstance(setting.default_value(home), Path)
                    else setting.default_value(home)
                ),
                "choices": list(setting.choices),
                "minimum": setting.minimum,
                "maximum": setting.maximum,
                "unit": setting.unit,
                "restart": setting.restart,
                "secret": setting.secret,
                "is_set": bool(value) if setting.secret else True,
                "source": sources[setting.key],
                "locked": sources[setting.key] == "environment",
                "impact": setting.impact,
            }
        )
    return out
