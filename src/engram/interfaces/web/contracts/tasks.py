"""Task completion contracts."""

from __future__ import annotations

from .common import Body, Model


class CompleteTaskRequest(Body):
    path: str
    task: str


class CompleteTaskResponse(Model):
    path: str
    task: str
    completed: bool
    due: str = ""
    repeat: str = ""
