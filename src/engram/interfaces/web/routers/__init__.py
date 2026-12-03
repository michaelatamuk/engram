"""JSON routers for the web transport."""

from __future__ import annotations

from . import backups, jobs, notes, reading, settings, stats

ROUTERS = (
    stats.router,
    notes.router,
    settings.router,
    reading.router,
    backups.router,
    jobs.router,
)

__all__ = ["ROUTERS"]
