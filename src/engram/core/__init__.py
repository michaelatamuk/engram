"""Pure domain logic: no database, no network, no filesystem.

The package is split by domain, not by layer:

- ``text`` — markdown chunking, links, entities and tasks;
- ``retrieval`` — query building, rank fusion, near-duplicates and metrics;
- ``prompting`` — context and prompt construction;
- ``errors`` — the shared exception taxonomy.

Callers may import either a domain module or the re-exported modules here::

    from engram.core import chunk
    from engram.core.text import chunk
    from engram.core.retrieval.query import parse

New modules join a domain when they have a clear owner. A domain becomes a
subpackage when it has three or more modules; ``core`` stays flat otherwise.
"""

from __future__ import annotations

from . import errors
from .prompting import prompt
from .retrieval import metrics, query, ranking, simhash
from .text import chunk, entities, links, properties, slug, tasks

__all__ = [
    "chunk",
    "entities",
    "errors",
    "links",
    "metrics",
    "prompt",
    "properties",
    "query",
    "ranking",
    "simhash",
    "slug",
    "tasks",
]
