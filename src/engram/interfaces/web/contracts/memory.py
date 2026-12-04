"""Entity memory and curated personal facts."""

from __future__ import annotations

from .common import Body, Model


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


class Fact(Model):
    path: str
    key: str
    subject: str
    scope: str = "user"
    created: str
    valid_from: str = ""
    confirmed: str = ""
    confirmations: int = 0
    strength: float = 0.0
    stale: bool = False
    remind: str = ""
    expires: str = ""
    text: str


class RecallResponse(Model):
    items: list[Fact]


class RememberRequest(Body):
    text: str
    key: str | None = None
    subject: str = "me"
    remind: str | None = None
    expires: str | None = None
    revive: bool = False
    scope: str | None = None


class RememberResponse(Model):
    path: str
    key: str
    created: str


class MemoryItem(Model):
    key: str
    text: str
    subject: str = "me"
    scope: str = "user"
    remind: str = ""
    expires: str = ""
    created: str = ""
    confirmed: str = ""


class MemoryExport(Model):
    version: int
    facts: list[MemoryItem]


class MemoryImportRequest(Body):
    facts: list[MemoryItem]


class MemoryImportResult(Model):
    imported: int
    failed: int
    errors: list[dict] = []


class ConfirmRequest(Body):
    key: str


class DuplicatePair(Model):
    keep: Fact
    drop: Fact
    score: float


class DuplicatesResponse(Model):
    items: list[DuplicatePair]


class MergeRequest(Body):
    keep: str
    drop: str


class MergeResponse(Model):
    kept: str
    dropped: str
    path: str


class ForgetRequest(Body):
    key: str
    reason: str = ""


class ForgetResponse(Model):
    path: str
    trashed: str


class FactRevision(Model):
    sha: str
    created: str


class WhyResponse(Model):
    path: str
    key: str
    subject: str
    scope: str = "user"
    created: str
    valid_from: str = ""
    confirmed: str = ""
    confirmations: int = 0
    strength: float = 0.0
    stale: bool = False
    supersedes: str = ""
    source: str
    remind: str = ""
    expires: str = ""
    text: str
    revisions: list[FactRevision]
    forgotten: bool = False
    reason: str = ""
