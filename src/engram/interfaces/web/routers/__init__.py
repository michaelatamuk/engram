"""JSON routers for the web transport."""

from __future__ import annotations

from . import (
    agents,
    backups,
    calendar,
    curation,
    daily,
    email,
    git,
    hygiene,
    jobs,
    memory,
    notes,
    reading,
    research,
    settings,
    shares,
    stats,
    tasks,
    weekly,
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
    tasks.router,
    email.router,
    shares.router,
    git.router,
    weekly.router,
)

__all__ = ["ROUTERS"]
