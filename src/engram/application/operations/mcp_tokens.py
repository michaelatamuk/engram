"""Create, list, revoke and resolve per-agent MCP tokens."""

from __future__ import annotations

import hashlib
import secrets
import sqlite3

from ...config import Settings
from ...core.errors import EngramError
from ...store import sqlite
from ...store.sqlite import token_usage
from ...store.sqlite import tokens as token_store
from ..clock import now
from ..knowledge.personal import validate_scope

VALID_SCOPES = {"read", "propose"}
SCOPE_ORDER = ("read", "propose")
FACT_ALL = "*"


def _ordered(scopes: set[str]) -> list[str]:
    return [scope for scope in SCOPE_ORDER if scope in scopes]


def _fact_scopes(value: str) -> list[str]:
    items = {item.strip() for item in value.split(",") if item.strip()}
    if not items:
        items = {"user"}
    for item in items:
        if item != FACT_ALL:
            validate_scope(item)
    return sorted(items)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_token(
    cfg: Settings, name: str, scopes: str, fact_scopes: str = "user"
) -> dict:
    label = name.strip()
    if not label:
        raise EngramError("token name is empty")
    requested = {
        item.strip() for item in scopes.split(",") if item.strip()
    }
    if not requested or "read" not in requested:
        raise EngramError("token scopes must include read")
    unknown = requested - VALID_SCOPES
    if unknown:
        raise EngramError(f"unknown scopes: {', '.join(sorted(unknown))}")
    facts = _fact_scopes(fact_scopes)

    token = f"engram_{secrets.token_urlsafe(32)}"
    created = now()
    conn = sqlite.connect(cfg.db_path)
    try:
        try:
            token_store.add(
                conn,
                label,
                _hash(token),
                ",".join(sorted(requested)),
                ",".join(facts),
                created,
            )
        except sqlite3.IntegrityError as exc:
            raise EngramError(f"token {label!r} already exists") from exc
        conn.commit()
    finally:
        conn.close()
    return {
        "name": label,
        "scopes": _ordered(requested),
        "fact_scopes": facts,
        "token": token,
        "created": created,
    }


def list_tokens(cfg: Settings) -> list[dict]:
    day = now()[:10]
    conn = sqlite.connect(cfg.db_path)
    try:
        rows = token_store.list_all(conn)
        usage = token_usage.all_today(conn, day)
    finally:
        conn.close()
    return [
        {
            "name": row["name"],
            "scopes": _ordered(
                {item for item in row["scopes"].split(",") if item}
            ),
            "fact_scopes": sorted(
                item for item in row["fact_scopes"].split(",") if item
            ),
            "created": row["created"],
            "last_used": row["last_used"] or "",
            "revoked": bool(row["revoked"]),
            "calls_today": usage.get(row["name"], 0),
        }
        for row in rows
    ]


def bump_mcp_call(cfg: Settings, agent: str) -> int:
    day = now()[:10]
    conn = sqlite.connect(cfg.db_path)
    try:
        count = token_usage.bump(conn, agent, day)
        conn.commit()
    finally:
        conn.close()
    return count


def revoke_token(cfg: Settings, name: str) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        changed = token_store.revoke(conn, name.strip())
        conn.commit()
    finally:
        conn.close()
    if not changed:
        raise EngramError(f"no active token named {name!r}")
    return {"revoked": name.strip()}


def resolve_token(cfg: Settings, token: str) -> dict | None:
    digest = _hash(token)
    conn = sqlite.connect(cfg.db_path)
    try:
        row = token_store.by_hash(conn, digest)
        if row is None or row["revoked"]:
            return None
        token_store.touch(conn, int(row["id"]), now())
        conn.commit()
    finally:
        conn.close()
    return {
        "name": row["name"],
        "scopes": _ordered(
            {item for item in row["scopes"].split(",") if item}
        ),
        "fact_scopes": sorted(
            item for item in row["fact_scopes"].split(",") if item
        ),
    }
