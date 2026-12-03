"""Link/merge proposals and contradiction checks."""

from __future__ import annotations

from typing import Any

from .common import Body, Model


class Proposal(Model):
    id: int
    kind: str
    payload: dict[str, Any]
    evidence: list[str]
    created: str


class ProposalsResponse(Model):
    items: list[Proposal]


class ProposeResponse(Model):
    merges: int
    links: int


class ProposalActionRequest(Body):
    id: int = 0


class ProposalAcceptResponse(Model):
    kind: str
    result: dict[str, Any]


class ProposalRejectResponse(Model):
    rejected: int


class ContradictionSide(Model):
    path: str
    snippet: str


class Contradiction(Model):
    entity: str
    a: ContradictionSide
    b: ContradictionSide


class ContradictionsResponse(Model):
    items: list[Contradiction]
