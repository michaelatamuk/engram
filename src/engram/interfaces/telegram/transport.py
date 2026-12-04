"""Telegram HTTP transport, isolated so the bot is testable without a network."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Protocol

from ...core.errors import EngramError


class Transport(Protocol):
    def get_updates(self, offset: int | None, timeout: int = 25) -> list[dict]: ...

    def send_message(self, chat_id: int | str, text: str) -> None: ...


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

    def send_message(self, chat_id: int | str, text: str) -> None:
        self._call("sendMessage", {"chat_id": chat_id, "text": text[:4000]}, 15)
