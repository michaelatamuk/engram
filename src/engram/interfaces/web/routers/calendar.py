"""Calendar feed for due tasks and annual reminders."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response

from .... import api
from ..deps import connection
from ..security import cfg_of

router = APIRouter()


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
