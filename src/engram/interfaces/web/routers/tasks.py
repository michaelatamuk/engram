"""Completing markdown tasks."""

from __future__ import annotations

from fastapi import APIRouter, Request

from .... import api
from ..contracts.tasks import CompleteTaskRequest, CompleteTaskResponse
from ..security import cfg_of, fail

router = APIRouter()


@router.post(
    "/api/tasks/complete",
    response_model=CompleteTaskResponse,
    openapi_extra={"summary": "Complete a task or advance a repeating one"},
)
def complete(request: Request, payload: CompleteTaskRequest) -> CompleteTaskResponse:
    if not payload.path.strip() or not payload.task.strip():
        fail(400, "path and task are required")
    try:
        return CompleteTaskResponse.model_validate(
            api.complete_task(cfg_of(request), payload.path, payload.task)
        )
    except RuntimeError as exc:
        fail(404, str(exc))
