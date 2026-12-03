"""Vault hygiene report."""

from __future__ import annotations

from .common import Model


class HygieneDuplicate(Model):
    id: int
    keep: str
    drop: str


class HygieneMissingLink(Model):
    id: int
    src: str
    dst: str


class HygieneBrokenLink(Model):
    src: str
    dst: str


class HygieneStaleNote(Model):
    path: str
    modified: str


class HygieneCounts(Model):
    duplicates: int
    missing_links: int
    broken_links: int
    orphans: int
    stale: int


class HygieneReport(Model):
    files: int
    duplicates: list[HygieneDuplicate]
    missing_links: list[HygieneMissingLink]
    broken_links: list[HygieneBrokenLink]
    orphans: list[str]
    stale: list[HygieneStaleNote]
    counts: HygieneCounts
