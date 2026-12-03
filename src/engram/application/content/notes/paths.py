"""Resolve a vault-relative path without escaping the vault."""

from __future__ import annotations

from pathlib import Path

from ....config import Settings
from ....core.errors import EngramError


def resolve_note(cfg: Settings, rel: str) -> Path:
    root = cfg.vault.resolve()
    target = (cfg.vault / rel).resolve()
    if target != root and root not in target.parents:
        raise EngramError(f"path is outside the vault: {rel}")
    return target
