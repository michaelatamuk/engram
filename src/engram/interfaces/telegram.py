"""Telegram capture bot: long polling, no dependencies, no webhook needed.

The transport is a protocol so the handler is tested without a network.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Protocol

from .. import api
from ..config import Settings
from ..core.errors import EngramError
from ..log import get
from ..parse import url as url_reader

log = get("telegram")

_SINGLE_URL = re.compile(r"^https?://\S+$")


class Transport(Protocol):
    def get_updates(self, offset: int | None, timeout: int = 25) -> list[dict]: ...

    def send_message(self, chat_id: int, text: str) -> None: ...


class HttpTransport:
    def __init__(self, token: str, base: str = "https://api.telegram.org") -> None:
        self.base = f"{base.rstrip('/')}/bot{token}"

    def _call(self, method: str, payload: dict, timeout: float):
        data = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base}/{method}",
            data=data,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = json.load(response)
        except urllib.error.URLError as exc:
            raise EngramError(f"telegram unreachable: {exc.reason}") from exc

        if not body.get("ok"):
            raise EngramError(f"telegram error: {body.get('description')}")
        return body.get("result")

    def get_updates(self, offset: int | None, timeout: int = 25) -> list[dict]:
        payload: dict = {"timeout": timeout}
        if offset is not None:
            payload["offset"] = offset
        return self._call("getUpdates", payload, timeout + 10) or []

    def send_message(self, chat_id: int, text: str) -> None:
        self._call("sendMessage", {"chat_id": chat_id, "text": text[:4000]}, 15)


def handle_update(update: dict, cfg: Settings) -> tuple[int | None, str | None]:
    """Turn one update into a capture and a reply. Returns (chat_id, reply)."""
    message = update.get("message") or {}
    chat_id = (message.get("chat") or {}).get("id")
    text = (message.get("text") or "").strip()

    if not text:
        return chat_id, "Send text or a link and I will file it."

    try:
        if _SINGLE_URL.match(text):
            title, page = url_reader.fetch(text)
            result = api.add_capture(cfg, page, source=text, title=title)
        else:
            result = api.add_capture(cfg, text, source="telegram")
    except EngramError as exc:
        return chat_id, f"Could not save that: {exc}"

    if result["duplicate"]:
        return chat_id, "Already saved."
    return chat_id, f"Saved to {result['path']}"


def drain(transport: Transport, cfg: Settings, offset: int | None) -> int | None:
    """Handle one batch of updates and return the next offset."""
    updates = transport.get_updates(offset)
    for update in updates:
        offset = int(update["update_id"]) + 1
        chat_id, reply = handle_update(update, cfg)
        if chat_id is not None and reply:
            transport.send_message(chat_id, reply)
    return offset


def run(
    cfg: Settings,
    token: str,
    transport: Transport | None = None,
    once: bool = False,
) -> int:
    transport = transport or HttpTransport(token)
    offset: int | None = None

    while True:
        offset = drain(transport, cfg, offset)
        if once:
            return 0
