"""Settings: describe, update, reset, export, import, impact and probes."""

from __future__ import annotations

from fastapi import APIRouter

from . import crud, probe

router = APIRouter()
router.include_router(crud.router)
router.include_router(probe.router)
