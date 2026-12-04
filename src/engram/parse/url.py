"""Fetch a web page safely: http(s) only, public addresses only, size capped.

A capture path that accepts arbitrary URLs is an SSRF hole: a note or a bot
message could ask the server to read its own metadata service. Every hop is
checked, including redirects.
"""

from __future__ import annotations

import html
import ipaddress
import re
import socket
import urllib.error
import urllib.parse
import urllib.request

from ..core.errors import EngramError

USER_AGENT = "engram/0.1 (+personal knowledge base)"
MAX_BYTES = 2_000_000
TIMEOUT = 10.0

_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)
_SCRIPT = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.S | re.I)
_TAG = re.compile(r"<[^>]+>")


def _blocked(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def check_url(url: str) -> None:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise EngramError(f"only http and https URLs are allowed, got {parsed.scheme!r}")
    if not parsed.hostname:
        raise EngramError(f"URL has no host: {url}")

    host = parsed.hostname
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None

    addresses = {str(literal)} if literal else set()
    if not addresses:
        try:
            addresses = {
                str(info[4][0]) for info in socket.getaddrinfo(host, None)
            }
        except socket.gaierror as exc:
            raise EngramError(f"cannot resolve {host}: {exc}") from exc

    for address in addresses:
        if _blocked(address):
            raise EngramError(f"refusing to fetch a private address: {address}")


class _GuardedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def plain_text(raw: str) -> str:
    cleaned = _SCRIPT.sub(" ", raw)
    text = _TAG.sub(" ", cleaned)
    return " ".join(html.unescape(text).split())


def fetch_raw(
    url: str, max_bytes: int = MAX_BYTES, timeout: float = TIMEOUT
) -> str:
    """Return the decoded response body for a public URL."""
    check_url(url)
    opener = urllib.request.build_opener(_GuardedRedirect())
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with opener.open(request, timeout=timeout) as response:
            raw_bytes = response.read(max_bytes + 1)
            charset = response.headers.get_content_charset() or "utf-8"
    except urllib.error.URLError as exc:
        raise EngramError(f"could not fetch {url}: {exc.reason}") from exc
    if len(raw_bytes) > max_bytes:
        raise EngramError(f"page is larger than {max_bytes} bytes: {url}")
    return raw_bytes.decode(charset, errors="replace")


def fetch(url: str, max_bytes: int = MAX_BYTES, timeout: float = TIMEOUT) -> tuple[str, str]:
    """Return ``(title, text)`` for a public page."""
    check_url(url)

    opener = urllib.request.build_opener(_GuardedRedirect())
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})

    try:
        with opener.open(request, timeout=timeout) as response:
            raw_bytes = response.read(max_bytes + 1)
            charset = response.headers.get_content_charset() or "utf-8"
    except urllib.error.URLError as exc:
        raise EngramError(f"could not fetch {url}: {exc.reason}") from exc

    if len(raw_bytes) > max_bytes:
        raise EngramError(f"page is larger than {max_bytes} bytes: {url}")

    raw = raw_bytes.decode(charset, errors="replace")

    try:
        import trafilatura

        extracted = trafilatura.extract(raw) or ""
    except ImportError:
        extracted = ""

    text = extracted or plain_text(raw)
    if not text.strip():
        raise EngramError(f"no readable text at {url}")

    match = _TITLE.search(raw)
    title = html.unescape(match.group(1)).strip() if match else url
    return title, text
