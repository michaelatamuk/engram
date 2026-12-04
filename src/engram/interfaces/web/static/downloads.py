"""Binary downloads: attachments, vault PDFs and the vault export."""

from __future__ import annotations

from fastapi import Request, Response

from .... import api
from ..security import cfg_of, fail, secure
from .files import CONTENT_TYPES


def attachment_response(request: Request, rel: str) -> Response:
    cfg = cfg_of(request)
    if not rel:
        fail(400, "missing path")
    try:
        target = api.attachment_file(cfg, rel)
    except RuntimeError as exc:
        fail(404, str(exc))

    suffix = target.suffix.lower()
    if suffix not in api.ATTACHMENT_SUFFIXES:
        fail(404, "file type not allowed")
    ctype = CONTENT_TYPES.get(suffix, "application/octet-stream")
    inline = suffix in {".png", ".jpg", ".jpeg", ".gif", ".webp"}
    disposition = "inline" if inline else "attachment"
    return secure(
        Response(
            target.read_bytes(),
            media_type=ctype,
            headers={
                "Content-Disposition": f'{disposition}; filename="{target.name}"',
                "Cache-Control": "private, max-age=86400",
                "Content-Security-Policy": "default-src 'none'; sandbox",
            },
        )
    )


def pdf_response(request: Request, rel: str) -> Response:
    """Serve a vault PDF for the canvas reader, never any other file type."""
    cfg = cfg_of(request)
    if not rel:
        fail(400, "missing path")
    try:
        target = api.pdf_file(cfg, rel)
    except RuntimeError as exc:
        fail(404, str(exc))

    return secure(
        Response(
            target.read_bytes(),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'inline; filename="{target.name}"',
                "Cache-Control": "private, max-age=86400",
            },
        )
    )


def site_response(request: Request) -> Response:
    cfg = cfg_of(request)
    try:
        result = api.export_site_bytes(cfg)
    except RuntimeError as exc:
        fail(500, str(exc))
    return secure(
        Response(
            result["data"],
            media_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="{result["filename"]}"'
            },
        )
    )


def vault_response(request: Request) -> Response:
    cfg = cfg_of(request)
    try:
        result = api.export_vault_bytes(cfg)
    except RuntimeError as exc:
        fail(500, str(exc))
    return secure(
        Response(
            result["data"],
            media_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="{result["filename"]}"'
            },
        )
    )
