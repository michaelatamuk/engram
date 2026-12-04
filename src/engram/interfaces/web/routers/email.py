"""Pull email from IMAP."""

from __future__ import annotations

from fastapi import APIRouter, Request

from .... import api
from ..contracts.email import EmailPullRequest, EmailPullResponse
from ..security import cfg_of, fail

router = APIRouter()


@router.post(
    "/api/email/pull",
    response_model=EmailPullResponse,
    openapi_extra={"summary": "Import the newest IMAP messages"},
)
def pull(request: Request, payload: EmailPullRequest) -> EmailPullResponse:
    try:
        return EmailPullResponse.model_validate(
            api.pull_email(cfg_of(request), payload.limit)
        )
    except RuntimeError as exc:
        fail(400, str(exc))
