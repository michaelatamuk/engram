"""URL- and filename-safe slugs derived from arbitrary text."""

from __future__ import annotations

import re

_SLUG = re.compile(r"[^a-z0-9]+")


def slugify(text: str, limit: int = 48) -> str:
    """Lowercase ASCII words joined by hyphens, capped at ``limit``."""
    slug = _SLUG.sub("-", text.lower()).strip("-")
    return slug[:limit].strip("-") or "capture"


# Short alias for callers that already use a slug helper.
slug = slugify
