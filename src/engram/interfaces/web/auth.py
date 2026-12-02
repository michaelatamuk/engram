"""HTTP Basic auth, enabled only when a token is configured."""

from __future__ import annotations

import base64
import hmac


def password_from_header(header: str) -> str | None:
    """Extract the password from an ``Authorization: Basic ...`` header."""
    if not header.startswith("Basic "):
        return None
    try:
        decoded = base64.b64decode(header[6:]).decode("utf-8")
    except Exception:
        return None
    _, _, password = decoded.partition(":")
    return password


def check(header: str, token: str) -> bool:
    """No token configured means the UI is open (localhost default)."""
    if not token:
        return True
    password = password_from_header(header)
    return password is not None and hmac.compare_digest(password, token)
