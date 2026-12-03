"""Notes near a note by content, with shared entities as a tie-breaker."""

from __future__ import annotations

from ...config import Settings
from ...store import vectors
from ..retrieval.search.hybrid import _cache


def related(conn, cfg: Settings, rel: str, k: int = 5) -> list[dict]:
    """Notes near this one by content, plus shared entities as a tie-breaker."""
    ids, matrix = _cache.load(conn, str(cfg.db_path))
    if len(ids) == 0:
        return []

    row = conn.execute("SELECT id FROM files WHERE path = ?", (rel,)).fetchone()
    if row is None:
        return []

    file_of = _cache.file_of
    by_file: dict[int, list[int]] = {}
    for index, chunk_id in enumerate(ids):
        by_file.setdefault(file_of[chunk_id], []).append(index)

    target = int(row["id"])
    if target not in by_file:
        return []

    def centroid(file_id: int) -> list[float]:
        return vectors.mean([matrix[index] for index in by_file[file_id]])

    target_centroid = centroid(target)

    entities_by_path: dict[str, set[str]] = {}
    for mention in conn.execute(
        "SELECT m.path AS path, e.name AS name FROM mentions m "
        "JOIN entities e ON e.id = m.entity_id"
    ).fetchall():
        entities_by_path.setdefault(mention["path"], set()).add(mention["name"])
    target_entities = entities_by_path.get(rel, set())

    paths = {
        int(item["id"]): item["path"]
        for item in conn.execute("SELECT id, path FROM files").fetchall()
    }

    scored: list[dict] = []
    for file_id in by_file:
        if file_id == target:
            continue
        path = paths.get(file_id)
        if path is None:
            continue

        similarity = vectors.cosine(target_centroid, [centroid(file_id)])[0]
        shared = target_entities & entities_by_path.get(path, set())
        bonus = 0.2 * (len(shared) / max(len(target_entities), 1))
        scored.append(
            {
                "path": path,
                "score": round(similarity + bonus, 4),
                "reason": (
                    f"shares {', '.join(sorted(shared))}" if shared else "similar content"
                ),
            }
        )

    scored.sort(key=lambda item: item["score"], reverse=True)
    return scored[:k]
