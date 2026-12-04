"""Git sync contracts."""

from __future__ import annotations

from .common import Body, Model


class GitStatus(Model):
    enabled: bool
    branch: str = ""
    remote: str = ""
    changed: list[str] = []
    ahead: int = 0
    behind: int = 0


class GitCommitRequest(Body):
    message: str = ""


class GitCommitResult(Model):
    committed: bool
    message: str
    status: GitStatus


class GitActionResult(Model):
    output: str
    status: GitStatus


class GitSyncResult(Model):
    committed: bool
    pull: str
    push: str
    status: GitStatus
