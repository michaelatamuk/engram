"""Daily notes and their templates."""

from __future__ import annotations

from .common import Body, Model


class TemplatesResponse(Model):
    items: list[str]


class TemplateResponse(Model):
    name: str
    content: str


class TemplateSaveRequest(Body):
    name: str = "daily"
    content: str = ""


class DailyRequest(Body):
    date: str | None = None
    template: str = "daily"


class DailyResponse(Model):
    path: str
    created: bool
