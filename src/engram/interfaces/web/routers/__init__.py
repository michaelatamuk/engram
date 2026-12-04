"""JSON routers for the web transport."""

from __future__ import annotations

from . import (
    agents,
    backups,
    calendar,
    curation,
    daily,
    hygiene,
    jobs,
    memory,
    notes,
    reading,
    research,
    settings,
    stats,
)

ROUTERS = (
    stats.router,
    agents.router,
    calendar.router,
    notes.router,
    settings.router,
    reading.router,
    research.router,
    curation.router,
    memory.router,
    daily.router,
    hygiene.router,
    backups.router,
    jobs.router,
)

__all__ = ["ROUTERS"]
