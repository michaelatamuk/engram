"""Export and import curated personal facts."""

from __future__ import annotations

from ...config import Settings
from ...core.errors import EngramError
from ...parse import frontmatter
from .personal import MEMORY_DIR, remember_fact

VERSION = 1


def export_facts(cfg: Settings) -> dict:
    root = cfg.vault / MEMORY_DIR
    facts: list[dict] = []
    if root.is_dir():
        for path in sorted(root.glob("*.md")):
            meta, body = frontmatter.split(
                path.read_text(encoding="utf-8", errors="replace")
            )
            if str(meta.get("type") or "") != "memory":
                continue
            facts.append(
                {
                    "key": str(meta.get("key") or path.stem),
                    "text": body.strip(),
                    "subject": str(meta.get("subject") or "me"),
                    "scope": str(meta.get("scope") or "user"),
                    "remind": str(meta.get("remind") or ""),
                    "expires": str(meta.get("expires") or ""),
                    "created": str(meta.get("created") or ""),
                    "confirmed": str(meta.get("confirmed") or ""),
                }
            )
    return {"version": VERSION, "facts": facts}


def import_facts(cfg: Settings, items: list[dict]) -> dict:
    imported = 0
    errors: list[dict] = []
    for item in items:
        key = str(item.get("key") or "").strip() or None
        try:
            remember_fact(
                cfg,
                str(item.get("text") or ""),
                key=key,
                subject=str(item.get("subject") or "me"),
                remind=str(item.get("remind") or "") or None,
                expires=str(item.get("expires") or "") or None,
                scope=str(item.get("scope") or "") or None,
            )
            imported += 1
        except EngramError as exc:
            errors.append({"key": key or "", "error": str(exc)})
    return {
        "imported": imported,
        "failed": len(errors),
        "errors": errors[:20],
    }
