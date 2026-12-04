"""Calendar feed for due tasks and annual reminders."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response

from .... import api
from ..contracts.calendar import FeedRevoked, FeedStatus, FeedToken
from ..deps import connection
from ..security import cfg_of

router = APIRouter()


@router.get(
    "/api/calendar/feed",
    response_model=FeedStatus,
    openapi_extra={"summary": "Calendar feed token status"},
)
def feed_status(request: Request) -> FeedStatus:
    return FeedStatus.model_validate(api.calendar_feed_status(cfg_of(request)))


@router.post(
    "/api/calendar/feed",
    response_model=FeedToken,
    openapi_extra={"summary": "Create or rotate the calendar feed token"},
)
def feed_create(request: Request) -> FeedToken:
    return FeedToken.model_validate(api.create_calendar_feed(cfg_of(request)))


@router.post(
    "/api/calendar/feed/revoke",
    response_model=FeedRevoked,
    openapi_extra={"summary": "Revoke the calendar feed token"},
)
def feed_revoke(request: Request) -> FeedRevoked:
    return FeedRevoked.model_validate(api.revoke_calendar_feed(cfg_of(request)))


@router.get(
    "/api/calendar.ics",
    openapi_extra={"summary": "iCalendar feed for tasks and reminders"},
)
def calendar(request: Request) -> Response:
    cfg = cfg_of(request)
    with connection(cfg) as conn:
        text = api.calendar_ics(conn, cfg)
    return Response(
        content=text,
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="engram.ics"'
        },
    )
