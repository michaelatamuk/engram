"""Probe a provider endpoint without exposing the key."""

from __future__ import annotations

import urllib.error
import urllib.request

from ....config import Settings
from ....core.errors import EngramError


def test_connection(cfg: Settings, service: str) -> dict:
    """A 3-second probe. Never returns or logs the key."""
    if service == "answers":
        base = cfg.llm_base_url
        key = cfg.llm_api_key
    elif service == "meaning":
        base = cfg.embed_base_url
        key = cfg.embed_api_key
    else:
        raise EngramError(f"unknown service: {service}")

    request = urllib.request.Request(
        base.rstrip("/") + "/models",
        headers={"Authorization": f"Bearer {key}"} if key else {},
    )
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            if 200 <= response.status < 300:
                return {"ok": True, "message": "The service answered."}
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            return {
                "ok": False,
                "message": "The service answered but refused the key.",
            }
        return {"ok": False, "message": f"The service answered with {exc.code}."}
    except Exception:  # noqa: BLE001 - the message is the product
        return {
            "ok": False,
            "message": f"Could not reach the service at {base}. Check the address.",
        }
    return {"ok": False, "message": "The service did not answer."}
