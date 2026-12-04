"""Calendar feed token contracts."""

from __future__ import annotations

from .common import Model


class FeedStatus(Model):
    enabled: bool
    created: str = ""


class FeedToken(Model):
    token: str
    path: str
    created: str


class FeedRevoked(Model):
    enabled: bool
    created: str = ""
