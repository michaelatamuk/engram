"""Saved reading, highlights, PDF pages and spaced reviews."""

from __future__ import annotations

from fastapi import APIRouter

from . import highlights, items, reviews

router = APIRouter()
router.include_router(items.router)
router.include_router(highlights.router)
router.include_router(reviews.router)
