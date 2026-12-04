"""Multipart uploads, speech capture and the PWA share target."""

from __future__ import annotations

import tempfile
import zipfile
from pathlib import Path
from typing import TypedDict
from urllib.parse import quote

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from ... import api
from ...providers import llm
from .contracts.operations import (
    ImportResponse,
    RestoreResponse,
    ShareResponse,
    TranscribeResponse,
    UploadResponse,
)
from .security import cfg_of, fail

router = APIRouter()


class Multipart(TypedDict):
    files: list[dict]
    fields: dict[str, str]


async def parse_multipart(request: Request) -> Multipart | None:
    ctype = request.headers.get("content-type", "")
    if not ctype.startswith("multipart/form-data"):
        return None
    try:
        form = await request.form()
    except Exception:  # noqa: BLE001 - malformed multipart is a client error
        return None
    files: list[dict] = []
    fields: dict[str, str] = {}
    for name, value in form.multi_items():
        if isinstance(value, UploadFile):
            try:
                files.append(
                    {"filename": value.filename or "", "data": await value.read()}
                )
            finally:
                await value.close()
        else:
            fields[name] = str(value)
    return {"files": files, "fields": fields}


def _upload(cfg, files: list[dict]) -> dict:
    """Dropped files: notes go to inbox/, other types to attachments/."""
    results: list[dict] = []
    for item in files:
        name = str(item.get("filename") or "upload")
        data = item.get("data") or b""
        suffix = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
        try:
            if suffix in api.NOTE_SUFFIXES:
                stored = api.upload_note(cfg, name, data)
            elif suffix in api.AUDIO_SUFFIXES:
                stored = {
                    **api.import_audio_data(cfg, name, data),
                    "kind": "audio",
                }
            else:
                stored = api.save_attachment(cfg, name, data)
            results.append({"name": name, **stored})
        except RuntimeError as exc:
            results.append({"name": name, "error": str(exc)})
    return {"files": results}


@router.post(
    "/api/upload",
    response_model=UploadResponse,
    openapi_extra={"summary": "Upload files"},
)
async def upload(request: Request) -> dict:
    parts = await parse_multipart(request)
    if parts is None:
        fail(400, "bad or oversized upload")
    return await run_in_threadpool(_upload, cfg_of(request), parts["files"])


@router.post(
    "/api/transcribe",
    response_model=TranscribeResponse,
    response_model_exclude_none=True,
    openapi_extra={"summary": "Transcribe a recording"},
)
async def transcribe(request: Request) -> dict:
    parts = await parse_multipart(request)
    if parts is None:
        fail(400, "bad or oversized upload")
    files = parts["files"]
    if not files:
        fail(400, "no recording")

    cfg = cfg_of(request)
    filename = files[0]["filename"]
    data = files[0]["data"]
    if not data:
        fail(400, "empty recording")
    try:
        text = await run_in_threadpool(
            llm.transcribe, data, filename or "note.webm", cfg
        )
    except RuntimeError as exc:
        return {"error": str(exc)}
    if not text:
        return {"error": "nothing was said"}
    result = await run_in_threadpool(api.add_capture, cfg, text, source="voice")
    return {"text": text, "path": result["path"]}


def _import(cfg, kind: str, name: str, data: bytes) -> dict[str, int]:
    suffix = Path(name).suffix.lower()
    if not suffix:
        if kind == "evernote":
            suffix = ".enex"
        elif kind == "history":
            suffix = ".sqlite"
        elif kind == "roam":
            suffix = ".json"
        elif kind == "apple":
            suffix = ".zip"
        else:
            suffix = ".csv"
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"upload{suffix}"
        path.write_bytes(data)
        if kind == "evernote":
            return api.import_evernote(cfg, path)
        if kind == "roam":
            return api.import_roam(cfg, path)
        if kind == "apple":
            return api.import_html_notes(cfg, path)
        if kind == "readwise":
            return api.import_readwise(cfg, path)
        return api.import_source(cfg, kind, path)


def _restore(
    cfg, data: bytes, password: str | None = None
) -> dict[str, int]:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "vault.zip"
        path.write_bytes(data)
        try:
            return api.restore(cfg, path, force=True, password=password)
        except zipfile.BadZipFile as exc:
            raise RuntimeError("this file is not a zip archive") from exc


def _import_tree(cfg, target: str, files: list[dict]) -> dict[str, int]:
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp)
        for item in files:
            rel = Path(str(item.get("filename") or "upload.md").replace("\\", "/"))
            if rel.is_absolute() or ".." in rel.parts:
                continue
            destination = source / rel
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(item.get("data") or b"")
        return api.import_folder(cfg, source, target)


@router.post(
    "/api/import/tree",
    response_model=ImportResponse,
    openapi_extra={"summary": "Import a folder of markdown"},
)
async def import_tree(request: Request) -> ImportResponse:
    parts = await parse_multipart(request)
    if parts is None:
        fail(400, "bad or oversized upload")
    files = parts["files"]
    if not files:
        fail(400, "no files")
    target = (parts["fields"].get("target") or "imported").strip().strip("/")
    if ".." in Path(target).parts:
        fail(400, "target must stay inside the vault")
    cfg = cfg_of(request)
    try:
        result = await run_in_threadpool(_import_tree, cfg, target, files)
    except RuntimeError as exc:
        fail(409, str(exc))
    return ImportResponse(kind="folder", result=result)


@router.post(
    "/api/import",
    response_model=ImportResponse,
    openapi_extra={"summary": "Import an Evernote or Readwise export"},
)
async def import_export(request: Request) -> ImportResponse:
    parts = await parse_multipart(request)
    if parts is None:
        fail(400, "bad or oversized upload")
    files = parts["files"]
    if not files:
        fail(400, "no file")
    kind = parts["fields"].get("kind", "").strip().lower()
    if kind not in {
        "evernote",
        "readwise",
        "roam",
        "apple",
        "epub",
        "transcript",
        "csv",
        "code",
        "bookmarks",
        "feeds",
        "rss",
        "chat",
        "image",
        "email",
        "mbox",
        "history",
    }:
        fail(400, "unknown import kind")
    cfg = cfg_of(request)
    try:
        result = await run_in_threadpool(
            _import,
            cfg,
            kind,
            files[0]["filename"],
            files[0]["data"],
        )
    except RuntimeError as exc:
        fail(409, str(exc))
    return ImportResponse(kind=kind, result=result)


@router.post(
    "/api/restore",
    response_model=RestoreResponse,
    openapi_extra={"summary": "Restore the vault from a backup zip"},
)
async def restore_vault(request: Request) -> RestoreResponse:
    parts = await parse_multipart(request)
    if parts is None:
        fail(400, "bad or oversized upload")
    if parts["fields"].get("confirm", "").lower() != "true":
        fail(400, "confirmation is required")
    files = parts["files"]
    if not files:
        fail(400, "no backup")
    cfg = cfg_of(request)
    try:
        result = await run_in_threadpool(
            _restore,
            cfg,
            files[0]["data"],
            (parts["fields"].get("password") or "").strip() or None,
        )
    except RuntimeError as exc:
        fail(409, str(exc))
    return RestoreResponse(result=result)


@router.post(
    "/share",
    response_model=ShareResponse,
    response_model_exclude_none=True,
    openapi_extra={"summary": "PWA share target"},
)
async def share(request: Request):
    """PWA share target: a phone sends title/text/url as multipart fields."""
    parts = await parse_multipart(request)
    if parts is None:
        fail(400, "bad or oversized upload")
    fields = parts["fields"]
    text = fields.get("text", "").strip()
    url = fields.get("url", "").strip()
    title = fields.get("title", "").strip()

    if not url and text.startswith(("http://", "https://")):
        url, text = text.split()[0], ""

    cfg = cfg_of(request)
    try:
        if url:
            result = await run_in_threadpool(api.capture_url, cfg, url)
        elif text:
            result = await run_in_threadpool(
                api.add_capture,
                cfg,
                text,
                source="share",
                title=title or None,
            )
        else:
            fail(400, "nothing to capture")
    except RuntimeError as exc:
        return {"error": str(exc)}

    if result.get("path"):
        return RedirectResponse(
            "/note?path=" + quote(str(result["path"]), safe=""),
            status_code=303,
        )
    return {"path": result.get("path"), "duplicate": result.get("duplicate", False)}


__all__ = ["Multipart", "parse_multipart", "router"]
