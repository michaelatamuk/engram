"""Feedback, verify, extract, upload, transcribe, share and job contracts."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from .common import Body, Model


class Job(Model):
    id: str
    kind: str
    status: Literal["running", "done", "failed"]
    counters: dict[str, int] | None = None
    error: str | None = None
    created: str | None = None
    updated: str | None = None
    started: str | None = None
    finished: str | None = None


class EncryptedBackupRequest(Body):
    password: str
    with_index: bool = False


class FeedbackResponse(Model):
    ok: bool


class VerifyResponse(Model):
    unsupported: list[str]
    error: str | None = None


class ExtractRow(Model):
    path: str
    values: dict[str, str]


class ExtractResponse(Model):
    columns: list[str]
    rows: list[ExtractRow]
    error: str | None = None


class ExportTextResponse(Model):
    text: str
    filename: str
    media: str


class UploadFileResult(Model):
    name: str
    path: str | None = None
    kind: str | None = None
    duplicate: bool | None = None
    error: str | None = None


class UploadResponse(Model):
    files: list[UploadFileResult]


class ImportResponse(Model):
    kind: str
    result: dict[str, int]


class AgentCall(Model):
    ts: str
    tool: str
    transport: str
    agent: str = ""
    ok: bool
    duration_ms: float
    error: str = ""


class AgentActivityResponse(Model):
    items: list[AgentCall]


class AgentStat(Model):
    name: str
    calls: int
    errors: int
    p50_ms: float


class AgentSummary(Model):
    total: int
    errors: int
    today: int
    p50_ms: float
    p95_ms: float
    by_tool: list[AgentStat]
    by_agent: list[AgentStat]


class AgentToken(Model):
    name: str
    scopes: list[str]
    fact_scopes: list[str]
    created: str
    last_used: str = ""
    revoked: bool
    calls_today: int = 0


class AgentTokensResponse(Model):
    items: list[AgentToken]


class AgentTokenCreate(Body):
    name: str
    scopes: str = "read,propose"
    fact_scopes: str = "user"


class AgentTokenCreated(Model):
    name: str
    scopes: list[str]
    fact_scopes: list[str]
    token: str
    created: str


class AgentTokenRevoke(Body):
    name: str


class AgentTokenRevoked(Model):
    revoked: str


class RestoreResponse(Model):
    result: dict[str, int]


class TranscribeResponse(Model):
    text: str | None = None
    path: str | None = None
    error: str | None = None


class ShareResponse(Model):
    path: str | None = None
    duplicate: bool | None = None
    error: str | None = None


# ------------------------------------------------------------- requests
class FeedbackRequest(Body):
    q: str = ""
    useful: bool = False
    sources: list[Any] = Field(default_factory=list)


class VerifyRequest(Body):
    q: str = ""
    answer: str = ""


class ExtractRequest(Body):
    paths: list[str] = Field(default_factory=list)
    columns: list[str] = Field(default_factory=list)


class ReindexRequest(Body):
    pass


__all__ = [
    "AgentActivityResponse",
    "AgentCall",
    "AgentStat",
    "AgentSummary",
    "AgentToken",
    "AgentTokenCreate",
    "AgentTokenCreated",
    "AgentTokenRevoke",
    "AgentTokenRevoked",
    "AgentTokensResponse",
    "EncryptedBackupRequest",
    "ExportTextResponse",
    "ExtractRequest",
    "ExtractResponse",
    "ExtractRow",
    "FeedbackRequest",
    "FeedbackResponse",
    "Job",
    "ReindexRequest",
    "ShareResponse",
    "TranscribeResponse",
    "UploadFileResult",
    "UploadResponse",
    "VerifyRequest",
    "VerifyResponse",
]
