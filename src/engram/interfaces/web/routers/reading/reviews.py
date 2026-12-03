"""Spaced-review endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from ..... import api
from ...contracts.reading import (
    ReviewAddRequest,
    ReviewAddResponse,
    ReviewAnswerRequest,
    ReviewAnswerResponse,
    ReviewsResponse,
)
from ...deps import connection
from ...security import cfg_of, fail

router = APIRouter()


@router.get("/api/reviews/due", response_model=ReviewsResponse)
def reviews_due(
    request: Request, limit: int = Query(default=20)
) -> ReviewsResponse:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        return ReviewsResponse.model_validate(
            {"items": api.due_reviews(conn, limit=int(limit or 20))}
        )


@router.post(
    "/api/reviews",
    response_model=ReviewAddResponse,
    openapi_extra={"summary": "Add a review card"},
)
def reviews_add(
    request: Request, payload: ReviewAddRequest | None = None
) -> ReviewAddResponse:
    body = payload or ReviewAddRequest()
    cfg = cfg_of(request)
    try:
        return ReviewAddResponse.model_validate(
            api.add_review(
                cfg,
                int(body.highlight_id or body.annotation_id or 0),
            )
        )
    except (RuntimeError, ValueError) as exc:
        fail(409, str(exc))


@router.post(
    "/api/reviews/answer",
    response_model=ReviewAnswerResponse,
    openapi_extra={"summary": "Answer a review card"},
)
def reviews_answer(
    request: Request, payload: ReviewAnswerRequest | None = None
) -> ReviewAnswerResponse:
    body = payload or ReviewAnswerRequest()
    cfg = cfg_of(request)
    try:
        return ReviewAnswerResponse.model_validate(
            api.answer_review(cfg, int(body.id or 0), body.result)
        )
    except (RuntimeError, ValueError) as exc:
        fail(409, str(exc))
