"""Email pull contracts."""

from __future__ import annotations

from .common import Body, Model


class EmailPullRequest(Body):
    limit: int | None = None


class EmailPullResponse(Model):
    checked: int
    imported: int
    skipped: int
    meetings: int = 0
    attachments: int = 0
