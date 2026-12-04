"""Weekly review contracts."""

from __future__ import annotations

from .common import Model


class WeeklyReview(Model):
    path: str
    week: str
    start: str
    end: str
    notes: int
    tasks: int
