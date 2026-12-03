"""Request body caps and the middleware that enforces them on real bytes."""

from __future__ import annotations

import json

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# Answer streams are cheap to start and expensive to hold; cap them.
MAX_JSON_BODY = 2 * 1024 * 1024
MAX_UPLOAD_BODY = 64 * 1024 * 1024
MULTIPART_PATHS = {
    "/api/upload",
    "/api/import",
    "/api/import/tree",
    "/api/restore",
    "/api/transcribe",
    "/share",
}


def _body_too_large_message(path: str, ctype: str) -> str:
    if ctype.startswith("multipart/form-data") and path in MULTIPART_PATHS:
        return "bad or oversized upload"
    return "request body is too large"


async def _send_json(send: Send, status: int, message: str) -> None:
    body = json.dumps({"error": message}).encode("utf-8")
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"application/json; charset=utf-8"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


class _BodyTooLarge(Exception):
    pass


class BodyLimitMiddleware:
    """Count the bytes a request actually sends, not just Content-Length.

    A chunked body has no declared length, so a header-only check lets it grow
    without bound. For JSON this wrapper drains up to the limit and replays the
    body, so an oversized request is rejected before the parser sees it. For
    multipart uploads it counts as Starlette streams into spooled files, which
    avoids buffering a second copy of a large upload.
    """

    def __init__(
        self,
        app: ASGIApp,
        json_limit: int = MAX_JSON_BODY,
        upload_limit: int = MAX_UPLOAD_BODY,
    ) -> None:
        self.app = app
        self.json_limit = json_limit
        self.upload_limit = upload_limit

    async def __call__(
        self, scope: Scope, receive: Receive, send: Send
    ) -> None:
        if scope["type"] != "http" or scope.get("method") not in {
            "POST",
            "PUT",
            "PATCH",
        }:
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        path = str(scope.get("path") or "")
        ctype = headers.get("content-type") or ""
        multipart = ctype.startswith("multipart/form-data")
        upload = multipart and path in MULTIPART_PATHS
        limit = self.upload_limit if upload else self.json_limit
        status = 400 if upload else 413
        message = _body_too_large_message(path, ctype)

        encoding = (headers.get("content-encoding") or "").lower()
        if encoding not in ("", "identity"):
            await _send_json(send, 415, "content encoding is not supported")
            return

        declared = headers.get("content-length")
        if declared is not None:
            try:
                length = int(declared)
            except ValueError:
                await _send_json(send, 400, "bad content length")
                return
            if length < 0:
                await _send_json(send, 400, "bad content length")
                return
            if length > limit:
                await _send_json(send, status, message)
                return

        if upload:
            await self._stream_upload(scope, receive, send, limit, status, message)
            return

        body = bytearray()
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            chunk = event.get("body", b"")
            if chunk:
                body.extend(chunk)
                if len(body) > limit:
                    await _send_json(send, status, message)
                    return
            if not event.get("more_body", False):
                break

        replayed = False

        async def replay() -> Message:
            nonlocal replayed
            if replayed:
                # StreamingResponse listens for http.disconnect after the
                # body. The original receive blocks there; returning an empty
                # body forever would spin the listener.
                return await receive()
            replayed = True
            return {
                "type": "http.request",
                "body": bytes(body),
                "more_body": False,
            }

        await self.app(scope, replay, send)

    async def _stream_upload(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
        limit: int,
        status: int,
        message: str,
    ) -> None:
        received = 0
        started = False

        async def limited_receive() -> Message:
            nonlocal received
            event = await receive()
            if event["type"] == "http.request":
                received += len(event.get("body", b""))
                if received > limit:
                    raise _BodyTooLarge
            return event

        async def tracked_send(event: Message) -> None:
            nonlocal started
            if event["type"] == "http.response.start":
                started = True
            await send(event)

        try:
            await self.app(scope, limited_receive, tracked_send)
        except _BodyTooLarge:
            if started:
                raise
            await _send_json(send, status, message)
