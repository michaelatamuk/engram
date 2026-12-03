"""Reading, highlight, review and PDF models and their request bodies."""

from __future__ import annotations

from typing import Any

from .common import Body, Model, TypedPropertyValue


# -------------------------------------------------------------- reading
class ReadingItem(Model):
    path: str
    title: str
    url: str
    author: str
    saved: str
    status: str
    highlights: int
    words: int


class HighlightRect(Model):
    x: float
    y: float
    width: float
    height: float


class Highlight(Model):
    id: int
    path: str
    quote: str
    comment: str
    start_off: int | None = None
    end_off: int | None = None
    created: str
    color: str
    orphaned: bool
    page: int | None = None
    rects: list[HighlightRect]
    tags: list[str] = []


class ReviewCard(Model):
    id: int
    highlight_id: int
    # Deprecated alias kept for clients released against v0.1.1.
    annotation_id: int
    path: str
    quote: str
    comment: str
    due: str
    interval: int
    streak: int
    orphaned: bool


class PdfPage(Model):
    page: int
    text: str


class PdfResponse(Model):
    path: str
    pages: list[PdfPage]


# ------------------------------------------------------------ mutations
class HighlightCreateResponse(Model):
    id: int
    path: str


class HighlightDeleteResponse(Model):
    deleted: int


class ReadingSaveResponse(Model):
    path: str | None = None
    duplicate: bool | None = None
    error: str | None = None


class ReadingStatusResponse(Model):
    path: str | None = None
    name: str | None = None
    value: TypedPropertyValue = None
    error: str | None = None


class HighlightNoteResponse(Model):
    path: str | None = None
    duplicate: bool | None = None


class ReviewAddResponse(Model):
    highlight_id: int
    # Deprecated alias kept for clients released against v0.1.1.
    annotation_id: int
    due: str
    interval: int


class ReviewAnswerResponse(Model):
    id: int
    due: str
    interval: int
    result: str


class ExportHighlightResponse(Model):
    text: str
    filename: str


class ReadingResponse(Model):
    items: list[ReadingItem]


class HighlightsResponse(Model):
    items: list[Highlight]


class ReviewsResponse(Model):
    items: list[ReviewCard]


# Deprecated import names; both routes return the same high-level shape.
AnnotationCreateResponse = HighlightCreateResponse
AnnotationDeleteResponse = HighlightDeleteResponse
AnnotationsResponse = HighlightsResponse


# ------------------------------------------------------------- requests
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


# Deprecated import names; the routers use the Highlight spellings.
AnnotationCreateRequest = HighlightCreateRequest
AnnotationDeleteRequest = HighlightDeleteRequest


__all__ = [
    "AnnotationCreateRequest",
    "AnnotationCreateResponse",
    "AnnotationDeleteRequest",
    "AnnotationDeleteResponse",
    "AnnotationsResponse",
    "ExportHighlightResponse",
    "Highlight",
    "HighlightCreateRequest",
    "HighlightCreateResponse",
    "HighlightDeleteRequest",
    "HighlightDeleteResponse",
    "HighlightNoteRequest",
    "HighlightNoteResponse",
    "HighlightRect",
    "HighlightsResponse",
    "PdfPage",
    "PdfResponse",
    "ReadingItem",
    "ReadingResponse",
    "ReadingSaveRequest",
    "ReadingSaveResponse",
    "ReadingStatusRequest",
    "ReadingStatusResponse",
    "ReviewAddRequest",
    "ReviewAddResponse",
    "ReviewAnswerRequest",
    "ReviewAnswerResponse",
    "ReviewCard",
    "ReviewsResponse",
]
