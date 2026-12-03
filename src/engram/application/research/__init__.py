"""Saved searches and the research notes they produce."""

from __future__ import annotations

from .run import RESEARCH_DIR, run_research
from .saved import add_saved_search, remove_saved_search, saved_searches

__all__ = [
    "RESEARCH_DIR",
    "add_saved_search",
    "remove_saved_search",
    "run_research",
    "saved_searches",
]
