"""Backlinks, outgoing links, broken links and the link neighbourhood."""

from __future__ import annotations

from pathlib import Path

from ...config import Settings
from ...core import links as core_links
from ...core.errors import EngramError
from ...store.sqlite import catalog as catalog_store
from ...store.sqlite import notes as note_store


def backlinks(conn, rel: str) -> list[dict]:
    key = core_links.normalise(rel)
    stem = Path(rel).stem.lower()
    return [
        {"src": row["src"], "alias": row["alias"]}
        for row in note_store.links_to(conn, {key, stem})
    ]


def outgoing(conn, rel: str) -> list[dict]:
    return [
        {"dst": row["dst"], "anchor": row["anchor"], "alias": row["alias"]}
        for row in note_store.links_from(conn, rel)
    ]


def broken_links(conn, cfg: Settings) -> list[dict]:
    keys: set[str] = set()
    for row in catalog_store.all_files(conn):
        keys.add(core_links.normalise(row["path"]))
        keys.add(Path(row["path"]).stem.lower())

    return [
        {"src": row["src"], "dst": row["dst"]}
        for row in note_store.all_links(conn)
        if row["dst"] not in keys
    ]


def _link_index(conn) -> tuple[dict[str, str], list[str]]:
    rows = catalog_store.all_files(conn)
    keys: dict[str, str] = {}
    for row in rows:
        keys.setdefault(Path(row["path"]).stem.lower(), row["path"])
        keys.setdefault(core_links.normalise(row["path"]), row["path"])
    return keys, [row["path"] for row in rows]


def neighbourhood(
    conn, cfg: Settings, rel: str, depth: int = 2, limit: int = 200
) -> dict:
    """The note's links up to `depth` hops, capped for the explorer."""
    if not cfg.graph:
        return {"disabled": True, "center": rel, "nodes": [], "edges": []}

    keys, paths = _link_index(conn)
    if rel not in paths:
        raise EngramError(f"not found: {rel}")

    adjacency: dict[str, set[str]] = {}
    for link in note_store.all_links(conn):
        target = keys.get(link["dst"])
        source = link["src"]
        if target is None or target == source:
            continue
        adjacency.setdefault(source, set()).add(target)
        adjacency.setdefault(target, set()).add(source)

    hops: dict[str, int] = {rel: 0}
    frontier = [rel]
    for step in range(1, max(depth, 0) + 1):
        following: list[str] = []
        for node in frontier:
            for neighbour in sorted(adjacency.get(node, ())):
                if neighbour in hops or len(hops) >= limit:
                    continue
                hops[neighbour] = step
                following.append(neighbour)
        frontier = following
        if not frontier or len(hops) >= limit:
            break

    nodes = [
        {"path": path, "depth": hops[path]}
        for path in sorted(hops, key=lambda item: (hops[item], item))
    ]
    edges = [
        {"source": source, "target": target}
        for source, targets in sorted(adjacency.items())
        if source in hops
        for target in sorted(targets)
        if target in hops and source < target
    ]
    return {"disabled": False, "center": rel, "nodes": nodes, "edges": edges}
