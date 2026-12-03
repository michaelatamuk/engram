"""The note graph, resolved to paths and capped for the client."""

from __future__ import annotations

from ...config import Settings
from ...store.sqlite import notes as note_store
from .links import _link_index


def graph(conn, cfg: Settings, limit: int = 1500) -> dict:
    """Notes and their links, resolved to paths and capped for the client."""
    if not cfg.graph:
        return {"disabled": True, "nodes": [], "edges": []}

    keys, paths = _link_index(conn)
    nodes = paths[:limit]
    known = set(nodes)

    edges: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for link in note_store.all_links(conn):
        target = keys.get(link["dst"])
        if target is None or target not in known or link["src"] not in known:
            continue
        pair = (link["src"], target)
        if pair in seen:
            continue
        seen.add(pair)
        edges.append({"source": pair[0], "target": pair[1]})

    return {"disabled": False, "nodes": nodes, "edges": edges[:4000]}
