"""Background reindex jobs."""

from __future__ import annotations

from fastapi import APIRouter, Request

from .... import api
from ..requests import ReindexRequest
from ..schemas import Job
from ..security import cfg_of, fail

router = APIRouter()


@router.post(
    "/api/jobs/reindex",
    response_model=Job,
    status_code=202,
    openapi_extra={"summary": "Start a reindex"},
)
async def jobs_reindex(
    request: Request, payload: ReindexRequest | None = None
) -> Job:
    _ = payload
    cfg = cfg_of(request)
    return Job.model_validate(api.start_reindex(cfg))


@router.get("/api/jobs/{job_id}", response_model=Job)
async def job_get(request: Request, job_id: str) -> Job:
    found = api.job(cfg_of(request), job_id)
    if found is None:
        fail(404, "no such job")
    return Job.model_validate(found)
