"""Watch the vault and re-index when it changes."""

from __future__ import annotations

from .poll import SIGNATURE_KEY, poll, signature
from .service import Watcher, run

__all__ = ["SIGNATURE_KEY", "Watcher", "poll", "run", "signature"]
