"""Request bodies, one model per JSON endpoint.

Fields keep their historical defaults so an empty object still reaches the
handler and produces the same one-sentence error it did before. Pydantic still
rejects a body that is not an object or whose values have the wrong type.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Body(BaseModel):
    model_config = ConfigDict(extra="allow")


class AskRequest(Body):
    q: str = ""
    history: list[dict[str, Any]] | None = None


class NoteWriteRequest(Body):
    path: str | None = None
    content: str = ""
    tags: list[str] = Field(default_factory=list)
    expected_sha: str | None = None


class NoteRenameRequest(Body):
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    from_: str = Field("", alias="from")
    to: str = ""


class NoteDeleteRequest(Body):
    path: str = ""


class NoteTagsRequest(Body):
    path: str = ""
    tags: list[str] = Field(default_factory=list)


class NoteBulkRequest(Body):
    action: str = ""
    paths: list[str] = Field(default_factory=list)
    value: str = ""


class NoteUndoRequest(Body):
    undo: str = ""


class NotePropertyRequest(Body):
    path: str = ""
    name: str = ""
    value: Any = None


class HighlightCreateRequest(Body):
    path: str = ""
    quote: str = ""
    comment: str = ""
    start: int | None = None
    end: int | None = None
    color: str = "amber"
    page: int | None = None
    rects: list[dict[str, Any]] | None = None


class HighlightDeleteRequest(Body):
    id: int = 0


class SchemaSaveRequest(Body):
    properties: list[dict[str, Any]] | None = None


class CaptureUrlRequest(Body):
    url: str = ""
    tags: list[str] = Field(default_factory=list)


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


class SettingsUpdateRequest(Body):
    values: dict[str, Any] | None = None
    surface: str = "web"


class SettingsResetRequest(Body):
    key: str = ""


class SettingsResetAllRequest(Body):
    confirm: bool = False


class SettingsImportRequest(Body):
    text: str = ""


class SettingsTestRequest(Body):
    service: str = "answers"


class ReadingSaveRequest(Body):
    url: str = ""
    author: str = ""


class ReadingStatusRequest(Body):
    path: str = ""
    status: str = ""


class HighlightNoteRequest(Body):
    id: int = 0


class ReviewAddRequest(Body):
    highlight_id: int = 0
    # Deprecated request field kept for clients released against v0.1.1.
    annotation_id: int = 0


class ReviewAnswerRequest(Body):
    id: int = 0
    result: str = ""


class ReindexRequest(Body):
    pass


# Deprecated import names; the routers use the Highlight spellings.
AnnotationCreateRequest = HighlightCreateRequest
AnnotationDeleteRequest = HighlightDeleteRequest

__all__ = [
    "AnnotationCreateRequest",
    "AnnotationDeleteRequest",
    "AskRequest",
    "CaptureUrlRequest",
    "ExtractRequest",
    "FeedbackRequest",
    "HighlightCreateRequest",
    "HighlightDeleteRequest",
    "HighlightNoteRequest",
    "NoteBulkRequest",
    "NoteDeleteRequest",
    "NotePropertyRequest",
    "NoteRenameRequest",
    "NoteTagsRequest",
    "NoteUndoRequest",
    "NoteWriteRequest",
    "ReadingSaveRequest",
    "ReadingStatusRequest",
    "ReindexRequest",
    "ReviewAddRequest",
    "ReviewAnswerRequest",
    "SchemaSaveRequest",
    "SettingsImportRequest",
    "SettingsResetAllRequest",
    "SettingsResetRequest",
    "SettingsTestRequest",
    "SettingsUpdateRequest",
    "VerifyRequest",
]
