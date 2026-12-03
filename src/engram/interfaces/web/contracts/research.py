"""Saved searches and the research runner."""

from __future__ import annotations

from .common import Body, Model


class SavedSearch(Model):
    name: str
    query: str
    frequency: str = "off"
    last_run: str | None = None
    last_research: str | None = None


class SavedSearchesResponse(Model):
    items: list[SavedSearch]


class SavedSearchRequest(Body):
    name: str = ""
    query: str = ""
    frequency: str = "off"


class SavedRemoveRequest(Body):
    name: str = ""


class SavedRemoveResponse(Model):
    removed: int


class ResearchRequest(Body):
    name: str | None = None
    force: bool = False


class ResearchWritten(Model):
    name: str
    path: str
    items: int


class ResearchResponse(Model):
    written: list[ResearchWritten]
