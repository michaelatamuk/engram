"""Vault creation and the parts of the tree that are never indexed."""

from __future__ import annotations

from pathlib import Path

from ....config import Settings

EXCLUDED_PARTS = {".engram-trash", ".git", ".obsidian", "node_modules", ".venv"}

STARTER_NOTE = """# Welcome

This vault is empty. Write `.md` files here, then run:

```bash
engram ingest
engram find "something you wrote"
```
"""


def ensure_vault(cfg: Settings) -> Path:
    vault = cfg.vault
    if not vault.exists():
        vault.mkdir(parents=True, exist_ok=True)
        (vault / "README.md").write_text(STARTER_NOTE, encoding="utf-8")
    return vault
