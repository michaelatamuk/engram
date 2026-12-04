"""Git status and sync actions for the vault."""

from __future__ import annotations

from fastapi import APIRouter, Request

from .... import api
from ..contracts.git import (
    GitActionResult,
    GitCommitRequest,
    GitCommitResult,
    GitStatus,
    GitSyncResult,
)
from ..security import cfg_of, fail

router = APIRouter()


@router.get(
    "/api/git",
    response_model=GitStatus,
    openapi_extra={"summary": "Git status for the vault"},
)
def git_status(request: Request) -> GitStatus:
    return GitStatus.model_validate(api.git_status(cfg_of(request)))


@router.post(
    "/api/git/commit",
    response_model=GitCommitResult,
    openapi_extra={"summary": "Commit vault changes"},
)
def git_commit(
    request: Request, payload: GitCommitRequest | None = None
) -> GitCommitResult:
    body = payload or GitCommitRequest()
    try:
        return GitCommitResult.model_validate(
            api.git_commit(cfg_of(request), body.message)
        )
    except RuntimeError as exc:
        fail(400, str(exc))


@router.post(
    "/api/git/pull",
    response_model=GitActionResult,
    openapi_extra={"summary": "Fast-forward the vault from its remote"},
)
def git_pull(request: Request) -> GitActionResult:
    try:
        return GitActionResult.model_validate(api.git_pull(cfg_of(request)))
    except RuntimeError as exc:
        fail(400, str(exc))


@router.post(
    "/api/git/push",
    response_model=GitActionResult,
    openapi_extra={"summary": "Push vault commits"},
)
def git_push(request: Request) -> GitActionResult:
    try:
        return GitActionResult.model_validate(api.git_push(cfg_of(request)))
    except RuntimeError as exc:
        fail(400, str(exc))


@router.post(
    "/api/git/sync",
    response_model=GitSyncResult,
    openapi_extra={"summary": "Commit, fast-forward and push"},
)
def git_sync(
    request: Request, payload: GitCommitRequest | None = None
) -> GitSyncResult:
    body = payload or GitCommitRequest()
    try:
        return GitSyncResult.model_validate(
            api.git_sync(cfg_of(request), body.message)
        )
    except RuntimeError as exc:
        fail(400, str(exc))
