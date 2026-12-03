"""JSON routers for the web transport."""

from __future__ import annotations

from . import backups, curation, jobs, notes, reading, research, settings, stats

ROUTERS = (
    stats.router,
    notes.router,
    settings.router,
    reading.router,
    research.router,
    curation.router,
    backups.router,
    jobs.router,
)

__all__ = ["ROUTERS"]
