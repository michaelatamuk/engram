"""Typed API shapes. The OpenAPI document is generated from these models."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Model(BaseModel):
    model_config = ConfigDict(extra="allow")


class Error(Model):
    error: str


# --------------------------------------------------------------- probes
class Healthz(Model):
    ok: bool


class Readyz(Model):
    ready: bool
    checks: dict[str, bool]
    files: int
    passages: int


class Csrf(Model):
    token: str


# --------------------------------------------------------------- search
class Stats(Model):
    files: int
    chunks: int
    vectors: int
    embedder: str
    vault: str
    vault_name: str
    obsidian: bool
    graph: bool
    welcome_only: bool


class Hit(Model):
    id: int | None = None
    path: str
    heading: str
    text: str
    snippet: str = ""
    cosine: float
    rrf: float | None = None
    simhash: int | None = None
    start: int | None = None
    end: int | None = None


class SearchResponse(Model):
    items: list[Hit]
    error: str | None = None


class Source(Model):
    n: int
    path: str
    heading: str
    start: int | None = None
    end: int | None = None
    cosine: float | None = None


class AskResponse(Model):
    answer: str | None = None
    sources: list[Source] | None = None
    error: str | None = None


class NoteResponse(Model):
    path: str
    text: str
    raw: str
    sha: str
    modified: str
    tags: list[str]
    title: str = ""
    url: str = ""
    author: str = ""
    status: str = ""


class Link(Model):
    src: str
    alias: str | None = None


class Outgoing(Model):
    dst: str
    anchor: str | None = None
    alias: str | None = None


class LinksResponse(Model):
    backlinks: list[Link]
    outgoing: list[Outgoing]


class RelatedHit(Model):
    path: str
    score: float
    reason: str


class RelatedResponse(Model):
    items: list[RelatedHit]


class Digest(Model):
    date: str
    recent: list[dict]
    tasks: list[dict]
    on_this_day: list[dict]
    projects: list[dict]
    zero_results: list[dict]
    serendipity: str | None = None
    saved: list[dict]
    reviews: list[dict]


class Job(Model):
    id: str
    kind: str
    status: str
    counters: dict | None = None
    error: str | None = None


class TagCount(Model):
    tag: str
    count: int


class TagsResponse(Model):
    items: list[TagCount]


class TimelineEntry(Model):
    path: str
    date: str


class TimelineMonth(Model):
    month: str
    items: list[TimelineEntry]


class TimelineResponse(Model):
    months: list[TimelineMonth]


class GraphEdge(Model):
    source: str
    target: str


class GraphResponse(Model):
    disabled: bool = False
    nodes: list[str]
    edges: list[GraphEdge]


class NeighbourhoodNode(Model):
    path: str
    depth: int


class NeighbourhoodResponse(Model):
    disabled: bool = False
    center: str
    nodes: list[NeighbourhoodNode]
    edges: list[GraphEdge]


class PdfPage(Model):
    page: int
    text: str


class PdfResponse(Model):
    path: str
    pages: list[PdfPage]


# -------------------------------------------------------------- settings
class SettingItem(Model):
    key: str
    label: str
    help: str
    group: str
    level: str
    kind: str
    value: object = None
    default: object = None
    choices: list[str]
    minimum: float | None = None
    maximum: float | None = None
    unit: str
    restart: bool
    secret: bool
    is_set: bool
    source: str
    locked: bool
    impact: str


class SettingsResponse(Model):
    settings: list[SettingItem]
    groups: list[str]
    file: str
    version: int


class SettingsUpdateResponse(Model):
    changes: dict[str, dict[str, Any]]
    settings: list[SettingItem]
    file: str | None = None
    surface: str | None = None


class SettingsResetResponse(Model):
    key: str
    removed: bool
    settings: list[SettingItem]


class SettingsResetAllResponse(Model):
    reset: bool
    backup: str | None = None


class SettingsExportResponse(Model):
    text: str
    file: str


class SettingsImpactItem(Model):
    key: str
    label: str
    message: str


class SettingsImpactResponse(Model):
    items: list[SettingsImpactItem]


class ConnectionResponse(Model):
    ok: bool
    message: str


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
    rects: list[dict]
    tags: list[str] = []


class ReviewCard(Model):
    id: int
    annotation_id: int
    path: str
    quote: str
    comment: str
    due: str
    interval: int
    streak: int
    orphaned: bool


class Health(Model):
    files: int
    passages: int
    last_changed: str
    answer_model: str
    answer_local: bool
    last_event: dict | None = None
    settings_file: str
    sentence: str


# ------------------------------------------------------------ properties
class PropertyDef(Model):
    name: str
    type: str
    scope: str
    options: list[str]


class NoteRow(Model):
    path: str
    created: str
    modified: str
    values: dict[str, Any]


class NotesListResponse(Model):
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    notes: list[NoteRow]
    schema_: list[PropertyDef] = Field(alias="schema")


class NotePropertiesResponse(Model):
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    schema_: list[PropertyDef] = Field(alias="schema")
    values: dict[str, Any]


class SchemaResponse(Model):
    properties: list[PropertyDef]


class SchemaSaveResponse(SchemaResponse):
    migration: list[dict]


# ------------------------------------------------------------ mutations
class NoteWriteResponse(Model):
    path: str
    sha: str | None = None
    duplicate: bool | None = None


class RenameResponse(Model):
    path: str


class DeleteResponse(Model):
    trashed: str


class TagsSetResponse(Model):
    path: str
    sha: str | None = None


class BulkResponse(Model):
    changed: int
    undo: str


class UndoResponse(Model):
    restored: int


class PropertySetResponse(Model):
    path: str
    name: str
    value: object = None


class AnnotationCreateResponse(Model):
    id: int
    path: str


class AnnotationDeleteResponse(Model):
    deleted: int


class FeedbackResponse(Model):
    ok: bool


class VerifyResponse(Model):
    unsupported: list[str]
    error: str | None = None


class ExtractResponse(Model):
    columns: list[str]
    rows: list[dict]
    error: str | None = None


class CaptureUrlResponse(Model):
    path: str | None = None
    duplicate: bool | None = None
    error: str | None = None


class ReadingSaveResponse(Model):
    path: str | None = None
    duplicate: bool | None = None
    error: str | None = None


class ReadingStatusResponse(Model):
    path: str | None = None
    name: str | None = None
    value: object = None
    error: str | None = None


class HighlightNoteResponse(Model):
    path: str | None = None
    duplicate: bool | None = None


class ReviewAddResponse(Model):
    annotation_id: int
    due: str
    interval: int


class ReviewAnswerResponse(Model):
    id: int
    due: str
    interval: int
    result: str


class ExportTextResponse(Model):
    text: str
    filename: str
    media: str


class ExportHighlightResponse(Model):
    text: str
    filename: str


class UploadResponse(Model):
    files: list[dict]


class TranscribeResponse(Model):
    text: str | None = None
    path: str | None = None
    error: str | None = None


class ShareResponse(Model):
    path: str | None = None
    duplicate: bool | None = None
    error: str | None = None


class ReadingResponse(Model):
    items: list[ReadingItem]


class HighlightsResponse(Model):
    items: list[Highlight]


class ReviewsResponse(Model):
    items: list[ReviewCard]


class AnnotationsResponse(Model):
    items: list[Highlight]


class UsageResponse(Model):
    items: list[dict]
    totals: dict
    days: int


MODELS: dict[str, type[Model]] = {
    "Error": Error,
    "Healthz": Healthz,
    "Readyz": Readyz,
    "Csrf": Csrf,
    "Stats": Stats,
    "Hit": Hit,
    "SearchResponse": SearchResponse,
    "Source": Source,
    "AskResponse": AskResponse,
    "NoteResponse": NoteResponse,
    "Link": Link,
    "Outgoing": Outgoing,
    "LinksResponse": LinksResponse,
    "RelatedHit": RelatedHit,
    "RelatedResponse": RelatedResponse,
    "Digest": Digest,
    "Job": Job,
    "TagCount": TagCount,
    "TagsResponse": TagsResponse,
    "TimelineEntry": TimelineEntry,
    "TimelineMonth": TimelineMonth,
    "TimelineResponse": TimelineResponse,
    "GraphEdge": GraphEdge,
    "GraphResponse": GraphResponse,
    "NeighbourhoodNode": NeighbourhoodNode,
    "NeighbourhoodResponse": NeighbourhoodResponse,
    "PdfPage": PdfPage,
    "PdfResponse": PdfResponse,
    "SettingItem": SettingItem,
    "SettingsResponse": SettingsResponse,
    "SettingsUpdateResponse": SettingsUpdateResponse,
    "SettingsResetResponse": SettingsResetResponse,
    "SettingsResetAllResponse": SettingsResetAllResponse,
    "SettingsExportResponse": SettingsExportResponse,
    "SettingsImpactItem": SettingsImpactItem,
    "SettingsImpactResponse": SettingsImpactResponse,
    "ConnectionResponse": ConnectionResponse,
    "ReadingItem": ReadingItem,
    "Highlight": Highlight,
    "ReviewCard": ReviewCard,
    "Health": Health,
    "PropertyDef": PropertyDef,
    "NoteRow": NoteRow,
    "NotesListResponse": NotesListResponse,
    "NotePropertiesResponse": NotePropertiesResponse,
    "SchemaResponse": SchemaResponse,
    "SchemaSaveResponse": SchemaSaveResponse,
    "NoteWriteResponse": NoteWriteResponse,
    "RenameResponse": RenameResponse,
    "DeleteResponse": DeleteResponse,
    "TagsSetResponse": TagsSetResponse,
    "BulkResponse": BulkResponse,
    "UndoResponse": UndoResponse,
    "PropertySetResponse": PropertySetResponse,
    "AnnotationCreateResponse": AnnotationCreateResponse,
    "AnnotationDeleteResponse": AnnotationDeleteResponse,
    "FeedbackResponse": FeedbackResponse,
    "VerifyResponse": VerifyResponse,
    "ExtractResponse": ExtractResponse,
    "CaptureUrlResponse": CaptureUrlResponse,
    "ReadingSaveResponse": ReadingSaveResponse,
    "ReadingStatusResponse": ReadingStatusResponse,
    "HighlightNoteResponse": HighlightNoteResponse,
    "ReviewAddResponse": ReviewAddResponse,
    "ReviewAnswerResponse": ReviewAnswerResponse,
    "ExportTextResponse": ExportTextResponse,
    "ExportHighlightResponse": ExportHighlightResponse,
    "UploadResponse": UploadResponse,
    "TranscribeResponse": TranscribeResponse,
    "ShareResponse": ShareResponse,
    "ReadingResponse": ReadingResponse,
    "HighlightsResponse": HighlightsResponse,
    "ReviewsResponse": ReviewsResponse,
    "AnnotationsResponse": AnnotationsResponse,
    "UsageResponse": UsageResponse,
}
