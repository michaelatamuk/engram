"""Import a folder of markdown into the vault."""

from __future__ import annotations

from pathlib import Path


def import_tree(source: Path, vault: Path, target: str) -> dict[str, int]:
    """Copy markdown files, preserving relative paths and skipping identical ones."""
    counts = {"imported": 0, "skipped": 0}

    for path in sorted(source.rglob("*.md")):
        rel = path.relative_to(source)
        destination = vault / target / rel

        if destination.is_file() and destination.read_bytes() == path.read_bytes():
            counts["skipped"] += 1
            continue

        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(path.read_bytes())
        counts["imported"] += 1

    return counts
