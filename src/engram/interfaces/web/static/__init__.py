"""The built client, its SPA fallback, and binary downloads.

The package is split by responsibility; this ``__init__`` re-exports the
public names the old flat ``static`` module exposed, so ``static.DIST_DIR``
and ``static.register`` keep working.
"""

from __future__ import annotations

from pathlib import Path

from .files import MISSING_UI, file_response
from .routes import register

DIST_DIR = Path(__file__).parent.parent / "dist"

__all__ = ["DIST_DIR", "MISSING_UI", "file_response", "register"]
