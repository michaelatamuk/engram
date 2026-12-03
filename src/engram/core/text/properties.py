"""Pure helpers that turn front matter into typed property values.

These functions do not touch the database or the filesystem: indexing and
the write-side property API both reuse them.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from ..errors import EngramError

PROPERTY_TYPES = (
    "text",
    "number",
    "date",
    "select",
    "multi-select",
    "checkbox",
    "url",
    "person",
)
RESERVED_META = {"tags", "tag", "created", "date"}


def flat_values(value: Any) -> list[str]:
    """One front matter value as the strings stored in the property index."""
    if isinstance(value, bool):
        return ["true" if value else "false"]
    if isinstance(value, (int, float)):
        return [str(value)]
    if isinstance(value, date) and not isinstance(value, datetime):
        return [value.isoformat()]
    if isinstance(value, list):
        out: list[str] = []
        for item in value:
            out.extend(flat_values(item))
        return out
    if value is None:
        return []
    text = str(value).strip()
    return [text] if text else []


def property_rows(meta: dict) -> list[tuple[str, str]]:
    """Indexable ``(name, value)`` rows, skipping reserved front matter."""
    rows: list[tuple[str, str]] = []
    for name, value in meta.items():
        if str(name).lower() in RESERVED_META:
            continue
        for flat in flat_values(value):
            rows.append((str(name), flat[:1000]))
    return rows


def coerce_property(value: Any, kind: str, options: list[str]) -> Any:
    """Convert a user edit to the property's type. None means remove it."""
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None

    if kind == "checkbox":
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in {"1", "true", "yes", "on", "✓"}

    if kind == "number":
        try:
            number = float(str(value).replace(",", "."))
        except ValueError:
            raise EngramError(f"not a number: {value!r}") from None
        return int(number) if number.is_integer() else number

    if kind == "date":
        text = str(value).strip()[:10]
        try:
            return date.fromisoformat(text).isoformat()
        except ValueError:
            raise EngramError(f"not a date (use YYYY-MM-DD): {value!r}") from None

    if kind == "multi-select":
        raw = value if isinstance(value, list) else str(value).split(",")
        items = [str(item).strip() for item in raw if str(item).strip()]
        if options:
            unknown = [item for item in items if item not in options]
            if unknown:
                raise EngramError(
                    f"unknown option(s) for this property: {', '.join(unknown)}"
                )
        return items

    text = str(value).strip()
    if kind == "select" and options and text not in options:
        raise EngramError(f"unknown option: {text!r}")
    return text
