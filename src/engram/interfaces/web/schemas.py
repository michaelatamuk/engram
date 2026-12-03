"""Typed API shapes. The OpenAPI document is generated from these models."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class Model(BaseModel):
    model_config = ConfigDict(extra="allow")


class Error(Model):
    error: str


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
    n: int
    path: str
    heading: str
    text: str
    start: int | None = None
    end: int | None = None
    cosine: float
    bm25: float


class SearchResponse(Model):
    items: list[Hit]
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


MODELS: dict[str, type[Model]] = {
    "Error": Error,
    "Stats": Stats,
    "Hit": Hit,
    "SearchResponse": SearchResponse,
    "NoteResponse": NoteResponse,
    "LinksResponse": LinksResponse,
    "RelatedResponse": RelatedResponse,
    "Digest": Digest,
    "Job": Job,
    "SettingItem": SettingItem,
    "SettingsResponse": SettingsResponse,
    "ReadingItem": ReadingItem,
    "Highlight": Highlight,
    "ReviewCard": ReviewCard,
    "Health": Health,
}


class ReadingResponse(Model):
    items: list[ReadingItem]


class HighlightsResponse(Model):
    items: list[Highlight]


class ReviewsResponse(Model):
    items: list[ReviewCard]


class UsageResponse(Model):
    items: list[dict]
    totals: dict
    days: int

MODELS.update(
    {
        "ReadingResponse": ReadingResponse,
        "HighlightsResponse": HighlightsResponse,
        "ReviewsResponse": ReviewsResponse,
        "UsageResponse": UsageResponse,
    }
)
