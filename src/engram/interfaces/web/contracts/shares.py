"""Public share link contracts."""

from __future__ import annotations

from .common import Body, Model


class ShareRequest(Body):
    path: str


class ShareLink(Model):
    id: str
    path: str
    created: str


class ShareToken(Model):
    id: str
    token: str
    path: str
    created: str


class SharesResponse(Model):
    items: list[ShareLink]


class ShareRevokeRequest(Body):
    id: str


class ShareRevoked(Model):
    revoked: bool
