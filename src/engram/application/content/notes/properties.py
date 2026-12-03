"""Write one typed front-matter property through the write path."""

from __future__ import annotations

from typing import Any

import yaml

from ....config import Settings
from ....core.errors import EngramError
from ....parse import frontmatter
from .paths import resolve_note
from .write import write_note


def set_property(cfg: Settings, rel: str, name: str, value: Any) -> dict:
    """Write one typed value into front matter through the single write path."""
    from ..properties import coerce_property, property_schema

    specs = {item["name"]: item for item in property_schema(cfg)}
    spec = specs.get(name, {"type": "text", "options": []})

    target = resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"not found: {rel}")

    meta, body = frontmatter.split(
        target.read_text(encoding="utf-8", errors="replace")
    )
    converted = coerce_property(
        value, spec["type"], spec.get("options") or []
    )
    if converted is None:
        meta.pop(name, None)
    else:
        meta[name] = converted

    front = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False).rstrip()
    write_note(cfg, rel, f"---\n{front}\n---\n{body}")
    return {"path": rel, "name": name, "value": converted}
