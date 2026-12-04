"""Deterministic link and merge proposals, and their review actions."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ...config import Settings
from ...core import chunk as core_chunk
from ...core import links as core_links
from ...core import simhash as core_simhash
from ...core.errors import EngramError
from ...core.text.slug import slugify
from ...parse import read_document
from ...store import sqlite
from ...store.sqlite import catalog as catalog_store
from ...store.sqlite import meta as meta_store
from ...store.sqlite import notes as note_store
from ...store.sqlite import proposals as proposal_store
from ..clock import now
from ..content.notes.lifecycle import delete_note
from ..content.notes.paths import resolve_note
from ..content.notes.write import write_note
from ..knowledge.personal import (
    forget_fact,
    remember_fact,
    validate_fact,
    validate_scope,
)
from ..retrieval.related import related

LINK_SCORE = 0.40
LINK_PER_NOTE = 3
LINK_SCAN = 200
LINK_DAILY_CAP = 20
WRITE_MAX = 200_000


def _link_budget(conn, day: str) -> int:
    used = int(meta_store.meta_get(conn, f"proposals.link.{day}") or 0)
    return max(LINK_DAILY_CAP - used, 0)


def _record_links(conn, day: str, added: int, before: int) -> None:
    if added:
        meta_store.meta_set(conn, f"proposals.link.{day}", str(before + added))


def _signature(kind: str, payload: dict) -> str:
    body = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(f"{kind}:{body}".encode()).hexdigest()


def _add(
    conn, kind: str, payload: dict, evidence: list[str], model: str = ""
) -> bool:
    return proposal_store.add_proposal(
        conn,
        _signature(kind, payload),
        kind,
        json.dumps(payload, ensure_ascii=False, sort_keys=True),
        json.dumps(evidence, ensure_ascii=False),
        model,
        now(),
    )


def _already_linked(conn, left: str, right: str) -> bool:
    left_keys = {core_links.normalise(left), Path(left).stem.lower()}
    right_keys = {core_links.normalise(right), Path(right).stem.lower()}

    outgoing = {
        row["dst"] for row in note_store.links_from(conn, left)
    } | {row["dst"] for row in note_store.links_from(conn, right)}
    return bool(outgoing & (left_keys | right_keys))


def propose(conn, cfg: Settings) -> dict[str, int]:
    """Generate deterministic proposals: near-duplicates and missing links.

    Link proposals come from shared entities and from vector similarity. The
    pair signature ignores the source, so a rejected pair is not proposed again
    by the other generator. At most ``LINK_DAILY_CAP`` new links are added per
    day; merges are not capped.
    """
    merges = 0
    links = 0
    day = now()[:10]
    budget = _link_budget(conn, day)
    before = LINK_DAILY_CAP - budget

    def add_link(source: str, target: str, evidence: list[str]) -> bool:
        nonlocal links
        if links >= budget:
            return False
        if _add(conn, "link", {"src": source, "dst": target}, evidence):
            links += 1
            return True
        return False

    files: list[tuple[str, int]] = []
    for row in catalog_store.all_files(conn):
        try:
            document = read_document(cfg.vault / row["path"])
        except OSError:
            continue
        pieces = core_chunk.split(document.text, cfg.chunk_size, cfg.chunk_overlap)
        body = " ".join(core_chunk.body_of(piece) for piece in pieces)
        files.append((row["path"], core_simhash.simhash(body)))

    for index, (path_a, hash_a) in enumerate(files):
        for path_b, hash_b in files[index + 1 :]:
            if core_simhash.hamming(hash_a, hash_b) <= 3 and _add(
                conn, "merge", {"keep": path_a, "drop": path_b}, [path_a, path_b]
            ):
                merges += 1

    rows = conn.execute(
        """
        SELECT e.name AS entity, m1.path AS a, m2.path AS b
        FROM mentions m1
        JOIN mentions m2 ON m1.entity_id = m2.entity_id AND m1.path < m2.path
        JOIN entities e ON e.id = m1.entity_id
        LIMIT 200
        """
    ).fetchall()

    for row in rows:
        source, target = row["a"], row["b"]
        if _already_linked(conn, source, target):
            continue
        add_link(source, target, [source, target, row["entity"]])

    seen: set[tuple[str, str]] = set()
    for source in [path for path, _ in files[:LINK_SCAN]]:
        if links >= budget:
            break
        for candidate in related(conn, cfg, source, k=LINK_PER_NOTE):
            target = candidate["path"]
            if target == source:
                continue
            pair = (source, target) if source < target else (target, source)
            if pair in seen:
                continue
            seen.add(pair)
            if candidate["score"] < LINK_SCORE:
                continue
            if _already_linked(conn, source, target):
                continue
            add_link(source, target, [source, target, candidate["reason"]])

    _record_links(conn, day, links, before)
    conn.commit()
    return {"merges": merges, "links": links}


def propose_write(
    cfg: Settings, path: str, content: str, reason: str = ""
) -> dict[str, object]:
    """Queue a note write for human approval; never writes the vault."""
    rel = path.strip().replace("\\", "/")
    if not rel:
        raise EngramError("missing path")
    if ".." in Path(rel).parts:
        raise EngramError("path must stay inside the vault")
    resolve_note(cfg, rel)
    if len(content) > WRITE_MAX:
        raise EngramError(f"content is too large (max {WRITE_MAX} characters)")

    conn = sqlite.connect(cfg.db_path)
    try:
        created = _add(
            conn,
            "write",
            {"path": rel, "content": content, "reason": reason.strip()},
            [rel, reason.strip()],
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "created": created,
        "path": rel,
        "status": "pending" if created else "already proposed",
    }


def propose_memory(
    cfg: Settings,
    text: str,
    key: str = "",
    subject: str = "me",
    remind: str = "",
    expires: str = "",
    scope: str = "",
) -> dict[str, object]:
    """Queue a personal fact for human approval; never writes it."""
    fact, reminder, expiry = validate_fact(text, remind, expires)
    scoped = validate_scope(scope)
    conn = sqlite.connect(cfg.db_path)
    try:
        created = _add(
            conn,
            "memory",
            {
                "text": fact,
                "key": key.strip(),
                "subject": subject.strip() or "me",
                "remind": reminder,
                "expires": expiry,
                "scope": scoped,
            },
            [subject.strip() or "me", scoped, reminder, expiry, fact[:120]],
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "created": created,
        "status": "pending" if created else "already proposed",
    }


def propose_memory_forget(
    cfg: Settings, key: str, reason: str = ""
) -> dict[str, object]:
    """Queue forgetting a personal fact for human approval."""
    slug = slugify(key, limit=60)
    conn = sqlite.connect(cfg.db_path)
    try:
        created = _add(
            conn,
            "memory_forget",
            {"key": slug, "reason": reason.strip()},
            [slug, reason.strip()],
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "created": created,
        "key": slug,
        "status": "pending" if created else "already proposed",
    }


def proposals(conn) -> list[dict]:
    return [
        {
            "id": row["id"],
            "kind": row["kind"],
            "payload": json.loads(row["payload"]),
            "evidence": json.loads(row["evidence"]),
            "created": row["created"],
        }
        for row in proposal_store.pending_proposals(conn)
    ]


def _apply(cfg: Settings, kind: str, payload: dict) -> dict:
    if kind == "link":
        source = str(payload["src"])
        stem = Path(str(payload["dst"])).with_suffix("").as_posix()
        target = resolve_note(cfg, source)
        text = target.read_text(encoding="utf-8")
        if f"[[{stem}]]" in text:
            return {"skipped": "already linked"}
        write_note(cfg, source, text.rstrip() + f"\n\nSee [[{stem}]].\n")
        return {"linked": f"{source} -> {stem}"}

    if kind == "merge":
        drop = str(payload["drop"])
        delete_note(cfg, drop)
        return {"trashed": drop, "kept": str(payload["keep"])}

    if kind == "write":
        result = write_note(cfg, str(payload["path"]), str(payload["content"]))
        return {"written": result["path"], "sha": result["sha"][:12]}

    if kind == "memory_forget":
        result = forget_fact(
            cfg,
            str(payload["key"]),
            str(payload.get("reason") or ""),
        )
        return {"forgotten": result["path"], "trashed": result["trashed"]}

    if kind == "memory":
        result = remember_fact(
            cfg,
            str(payload["text"]),
            key=str(payload.get("key") or "") or None,
            subject=str(payload.get("subject") or "me"),
            remind=str(payload.get("remind") or "") or None,
            expires=str(payload.get("expires") or "") or None,
            scope=str(payload.get("scope") or "user"),
        )
        return {"memory": result["path"], "key": result["key"]}

    if kind == "research":
        return {"note": str(payload.get("note", "")), "kept": "review only"}

    return {"skipped": f"unknown kind {kind}"}


def accept_proposal(cfg: Settings, proposal_id: int) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        row = proposal_store.proposal(conn, proposal_id)
    finally:
        conn.close()

    if row is None:
        raise EngramError(f"no proposal {proposal_id}")
    if row["status"] != "pending":
        raise EngramError(f"proposal {proposal_id} is already {row['status']}")

    payload = json.loads(row["payload"])
    result = _apply(cfg, row["kind"], payload)

    conn = sqlite.connect(cfg.db_path)
    try:
        proposal_store.set_proposal_status(conn, proposal_id, "accepted")
        conn.commit()
    finally:
        conn.close()

    return {"kind": row["kind"], "result": result}


def reject_proposal(cfg: Settings, proposal_id: int) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        proposal_store.set_proposal_status(conn, proposal_id, "rejected")
        conn.commit()
    finally:
        conn.close()
    return {"rejected": proposal_id}
