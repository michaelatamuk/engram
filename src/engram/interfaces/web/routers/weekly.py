"""Write the weekly review note."""

from __future__ import annotations

from fastapi import APIRouter, Request

from .... import api
from ..contracts.weekly import WeeklyReview
from ..security import cfg_of, fail

router = APIRouter()


@router.post(
    "/api/weekly",
    response_model=WeeklyReview,
    openapi_extra={"summary": "Write this week's review note"},
)
def write_weekly(request: Request) -> WeeklyReview:
    try:
        return WeeklyReview.model_validate(api.weekly_review(cfg_of(request)))
    except RuntimeError as exc:
        fail(400, str(exc))
