"""Notes, links and typed properties."""

from __future__ import annotations

from fastapi import APIRouter

from . import bulk, capture, history, read, schema, write

router = APIRouter()
router.include_router(read.router)
router.include_router(schema.router)
router.include_router(write.router)
router.include_router(history.router)
router.include_router(bulk.router)
router.include_router(capture.router)
