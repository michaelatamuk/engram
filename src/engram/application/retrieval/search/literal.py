"""Exhaustive literal search over the vault files."""

from __future__ import annotations

from ....config import Settings
from ....core import query as core_query
from ....parse import read_document
from ....store.sqlite import catalog as catalog_store


def matches(conn, cfg: Settings, query: str) -> dict:
    """Exhaustive literal search: every occurrence, not the best five.

    Reads the files from the vault so the count is exact even with overlapping
    chunks. This is the expensive mode; it is not on the answer path.
    """
    parsed = core_query.parse(query)
    term = parsed.text
    if not term:
        return {"term": "", "total": 0, "files": [], "scanned": 0}

    allowed: set[int] | None = None
    if parsed.filters.any():
        allowed = catalog_store.file_ids_for(
            conn,
            path=parsed.filters.path,
            tags=parsed.filters.tags,
            after=parsed.filters.after,
            before=parsed.filters.before,
        )
        if allowed is not None and not allowed:
            return {"term": term, "total": 0, "files": [], "scanned": 0}

    needle = term.lower()
    per_file: dict[str, int] = {}
    scanned = 0

    for row in catalog_store.all_files(conn):
        if allowed is not None and row["id"] not in allowed:
            continue
        path = cfg.vault / row["path"]
        try:
            text = read_document(path).text
        except OSError:
            continue
        scanned += 1
        count = text.lower().count(needle)
        if count:
            per_file[row["path"]] = count

    files = [
        {"path": path, "count": count}
        for path, count in sorted(
            per_file.items(), key=lambda pair: pair[1], reverse=True
        )
    ]
    return {
        "term": term,
        "total": sum(per_file.values()),
        "files": files,
        "scanned": scanned,
    }
