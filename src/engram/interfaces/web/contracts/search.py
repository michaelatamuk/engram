"""Stats, search, ask, digest, related, tags, timeline, graph and usage models."""

from __future__ import annotations

from typing import Any

from .common import Body, Model
from .reading import ReviewCard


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
    vector_rank: int | None = None
    fts_rank: int | None = None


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


class RelatedHit(Model):
    path: str
    score: float
    reason: str


class RelatedResponse(Model):
    items: list[RelatedHit]


class EventRef(Model):
    ts: str
    kind: str
    ref: str


class DigestTask(Model):
    path: str
    task: str
    due: str = ""
    repeat: str = ""


class DigestMeeting(Model):
    path: str
    summary: str
    start: str
    location: str = ""


class DigestReminder(Model):
    path: str
    title: str
    date: str
    days: int


class DigestOnThisDay(Model):
    path: str
    created: str


class DigestProject(Model):
    project: str
    notes: int


class DigestZeroResult(Model):
    text: str
    ts: str
    attempts: int


class DigestSaved(Model):
    name: str
    query: str = ""
    count: int
    top: str | None = None
    stale: bool = False


class Digest(Model):
    date: str
    recent: list[EventRef]
    tasks: list[DigestTask]
    meetings: list[DigestMeeting] = []
    reminders: list[DigestReminder]
    on_this_day: list[DigestOnThisDay]
    projects: list[DigestProject]
    zero_results: list[DigestZeroResult]
    serendipity: str | None = None
    saved: list[DigestSaved]
    reviews: list[ReviewCard]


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


class UsageItem(Model):
    day: str
    purpose: str
    model: str
    calls: int
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    latency_ms: int | None = None


class UsageTotals(Model):
    calls: int
    prompt_tokens: int
    completion_tokens: int


class UsageResponse(Model):
    items: list[UsageItem]
    totals: UsageTotals
    days: int


# ------------------------------------------------------------- requests
class AskRequest(Body):
    q: str = ""
    history: list[dict[str, Any]] | None = None


__all__ = [
    "AskRequest",
    "AskResponse",
    "Digest",
    "DigestOnThisDay",
    "DigestReminder",
    "DigestProject",
    "DigestSaved",
    "DigestTask",
    "DigestZeroResult",
    "EventRef",
    "GraphEdge",
    "GraphResponse",
    "Hit",
    "NeighbourhoodNode",
    "NeighbourhoodResponse",
    "RelatedHit",
    "RelatedResponse",
    "SearchResponse",
    "Source",
    "Stats",
    "TagCount",
    "TagsResponse",
    "TimelineEntry",
    "TimelineMonth",
    "TimelineResponse",
    "UsageItem",
    "UsageResponse",
    "UsageTotals",
]
