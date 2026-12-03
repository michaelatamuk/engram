"""Entity memory: the entity list, one memory record and rebuild."""

from __future__ import annotations

from .common import Model


class Entity(Model):
    name: str
    kind: str
    salience: float
    pinned: bool


class EntitiesResponse(Model):
    items: list[Entity]


class Mention(Model):
    path: str
    created: str
    snippet: str


class MemoryRecord(Model):
    name: str
    salience: float
    pinned: bool
    mentions: list[Mention]


class MemoryRebuildResponse(Model):
    entities: int
    mentions: int
