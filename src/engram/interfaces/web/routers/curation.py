"""Proposal review and contradiction checks."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from .... import api
from ..contracts.curation import (
    ContradictionsResponse,
    ProposalAcceptResponse,
    ProposalActionRequest,
    ProposalRejectResponse,
    ProposalsResponse,
    ProposeResponse,
)
from ..deps import connection
from ..security import cfg_of, fail

router = APIRouter()


@router.get(
    "/api/proposals",
    response_model=ProposalsResponse,
    openapi_extra={"summary": "Pending proposals"},
)
def proposals(request: Request) -> ProposalsResponse:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return ProposalsResponse.model_validate(
            {"items": api.proposals(conn)}
        )


@router.post(
    "/api/proposals/generate",
    response_model=ProposeResponse,
    openapi_extra={"summary": "Generate proposals"},
)
def proposals_generate(request: Request) -> ProposeResponse:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return ProposeResponse.model_validate(api.propose(conn, cfg))


@router.post(
    "/api/proposals/accept",
    response_model=ProposalAcceptResponse,
    openapi_extra={"summary": "Accept a proposal"},
)
def proposals_accept(
    request: Request, payload: ProposalActionRequest | None = None
) -> ProposalAcceptResponse:
    body = payload or ProposalActionRequest()
    if body.id <= 0:
        fail(400, "missing id")
    cfg = cfg_of(request)
    try:
        return ProposalAcceptResponse.model_validate(
            api.accept_proposal(cfg, body.id)
        )
    except RuntimeError as exc:
        fail(409, str(exc))


@router.post(
    "/api/proposals/reject",
    response_model=ProposalRejectResponse,
    openapi_extra={"summary": "Reject a proposal"},
)
def proposals_reject(
    request: Request, payload: ProposalActionRequest | None = None
) -> ProposalRejectResponse:
    body = payload or ProposalActionRequest()
    if body.id <= 0:
        fail(400, "missing id")
    cfg = cfg_of(request)
    try:
        return ProposalRejectResponse.model_validate(
            api.reject_proposal(cfg, body.id)
        )
    except RuntimeError as exc:
        fail(409, str(exc))


@router.get(
    "/api/contradictions",
    response_model=ContradictionsResponse,
    openapi_extra={"summary": "Contradictions between mentions"},
)
def contradictions(
    request: Request, limit: int = Query(default=5)
) -> ContradictionsResponse:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        items = api.contradictions(conn, cfg, limit=min(max(limit, 1), 20))
    return ContradictionsResponse.model_validate({"items": items})
