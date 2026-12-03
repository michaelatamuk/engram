"""Public facade for the application use cases.

Interfaces (CLI, web, MCP) import from here. The implementation lives in
``engram.application`` and is re-exported so older import paths keep working.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
import urllib.error
import urllib.request
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import yaml

from .application.clock import now
from .application.index import entity_names as _entity_names
from .application.index import index_highlight as _index_highlight
from .application.index import ingest, reanchor_highlights
from .application.index import record_entities as _record_entities
from .application.notes import delete_note, resolve_note, write_note
from .application.search import _cache, _search
from .application.search import take_model_call as _take_model_call
from .config import Settings
from .core import chunk as core_chunk
from .core import links as core_links
from .core import prompt as core_prompt
from .core import simhash as core_simhash
from .core.errors import Conflict, EngramError, IndexStale  # noqa: F401
from .core.text.properties import PROPERTY_TYPES, RESERVED_META, coerce_property  # noqa: F401
from .core.text.slug import slugify
from .log import get
from .parse import SUPPORTED, Document, frontmatter, read_document  # noqa: F401
from .parse import url as url_reader
from .parse.importers import enex as enex_importer
from .parse.importers import tree as tree_importer
from .providers import llm
from .store import sqlite, vectors

log = get("api")
_now = now
_slug = slugify







































def _answer_system(cfg: Settings) -> str:
    extra: list[str] = []
    if cfg.answer_length == "short":
        extra.append("Keep the answer under three sentences.")
    elif cfg.answer_length == "long":
        extra.append("Explain the reasoning in a few short paragraphs.")
    if cfg.answer_language != "auto":
        extra.append(f"Answer in {cfg.answer_language}.")
    return core_prompt.SYSTEM + ("\n" + " ".join(extra) if extra else "")


def answer(
    conn,
    cfg: Settings,
    question: str,
    k: int = 6,
    history: list[dict] | None = None,
) -> dict:
    hits = _search(conn, cfg, question, k=k)
    try:
        sqlite.log_query(conn, _now(), question, "answer", len(hits))
        conn.commit()
    except Exception as exc:  # noqa: BLE001
        log.warning("could not log the question: %s", exc)

    if not hits:
        return {"answer": core_prompt.NO_ANSWER, "sources": []}

    if not _take_model_call():
        return {
            "answer": (
                "This question used its model budget. Try a shorter question "
                "or raise Model calls per question in Settings."
            ),
            "sources": [],
        }

    text = llm.chat(
        _answer_system(cfg),
        core_prompt.build_prompt(question, hits, core_prompt.new_nonce(), history),
        cfg,
        purpose="answer",
    )
    return {
        "answer": text,
        "sources": [
            {
                "n": index,
                "path": hit["path"],
                "heading": hit["heading"],
                "cosine": hit["cosine"],
            }
            for index, hit in enumerate(hits, start=1)
        ],
    }


def stats(conn, cfg: Settings) -> dict:
    data: dict = dict(sqlite.counts(conn))
    paths = {row["path"] for row in sqlite.all_files(conn)}
    data.update(
        {
            "embedder": f"{cfg.embed_backend}:{cfg.embed_model}",
            "vault": str(cfg.vault),
            "index": str(cfg.db_path),
            "vault_name": cfg.vault.name,
            "obsidian": (cfg.vault / ".obsidian").is_dir(),
            "graph": cfg.graph,
            "welcome_only": paths <= {"README.md"},
        }
    )
    return data














def memory(conn, cfg: Settings, name: str) -> dict | None:
    """Everything the base remembers about one entity, in time order."""
    key = name.strip().lower()
    row = sqlite.entity_row(conn, key)
    if row is None:
        return None

    mentions = sqlite.entity_mentions(conn, key)
    return {
        "name": row["display"],
        "salience": row["salience"],
        "pinned": bool(row["pinned"]),
        "mentions": [
            {
                "path": mention["path"],
                "created": mention["created"],
                "snippet": mention["snippet"],
            }
            for mention in mentions
        ],
    }


def entities(conn, cfg: Settings, limit: int = 50) -> list[dict]:
    return [
        {
            "name": row["display"],
            "kind": row["kind"],
            "salience": row["salience"],
            "pinned": bool(row["pinned"]),
        }
        for row in sqlite.all_entities(conn, limit)
    ]


def rebuild_entities(conn, cfg: Settings) -> dict[str, int]:
    """Re-extract every entity from the vault. Events are untouched."""
    sqlite.clear_memory(conn)
    entities_count = 0

    for row in sqlite.all_files(conn):
        path = cfg.vault / row["path"]
        try:
            document = read_document(path)
        except OSError:
            continue
        entities_count += _record_entities(conn, cfg, row["path"], document)

    conn.commit()
    return {
        "entities": len(sqlite.all_entities(conn, 10_000)),
        "mentions": entities_count,
    }




def _front_matter(created: str, source: str, tags: tuple[str, ...]) -> str:
    tag_list = ", ".join(json.dumps(tag, ensure_ascii=False) for tag in tags)
    return (
        "---\n"
        f"created: {json.dumps(created)}\n"
        f"source: {json.dumps(source, ensure_ascii=False)}\n"
        f"tags: [{tag_list}]\n"
        "---\n"
    )


def add_capture(
    cfg: Settings,
    text: str,
    source: str = "text",
    tags: tuple[str, ...] = (),
    title: str | None = None,
    index: bool = True,
) -> dict:
    """Write text into inbox/ and index it. Returns path and duplicate flag."""
    body = text.strip()
    if not body:
        raise EngramError("nothing to capture")

    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    created = datetime.now(UTC).astimezone().isoformat(timespec="seconds")

    conn = sqlite.connect(cfg.db_path)
    try:
        existing = sqlite.find_capture(conn, digest)
        if existing is not None and (cfg.vault / existing["path"]).is_file():
            return {"path": existing["path"], "duplicate": True}

        heading = (title or body.splitlines()[0] or "Capture").strip()[:80]
        rel = f"inbox/{created[:10]}-{_slug(heading)}-{digest[:8]}.md"
        target = cfg.vault / rel
        target.parent.mkdir(parents=True, exist_ok=True)

        content = _front_matter(created, source, tags)
        if not body.lstrip().startswith("#"):
            content += f"# {heading}\n\n"
        content += body + "\n"
        target.write_text(content, encoding="utf-8")

        sqlite.save_capture(conn, digest, rel, created)
        conn.commit()
        if index:
            ingest(conn, cfg)
        return {"path": rel, "duplicate": False}
    finally:
        conn.close()


def triage(cfg: Settings) -> list[dict]:
    inbox = cfg.vault / "inbox"
    if not inbox.is_dir():
        return []

    pending: list[dict] = []
    for path in sorted(inbox.glob("*.md")):
        meta, body = frontmatter.split(
            path.read_text(encoding="utf-8", errors="replace")
        )
        if frontmatter.tags_of(meta):
            continue
        title = next(
            (line[2:].strip() for line in body.splitlines() if line.startswith("# ")),
            path.stem,
        )
        pending.append(
            {
                "path": str(path.relative_to(cfg.vault)).replace("\\", "/"),
                "title": title,
                "created": str(meta.get("created", "")),
            }
        )
    return pending


def import_folder(cfg: Settings, source: Path, target: str) -> dict[str, int]:
    """Copy a markdown tree into the vault and index it once."""
    counts = tree_importer.import_tree(source, cfg.vault, target)

    conn = sqlite.connect(cfg.db_path)
    try:
        ingest(conn, cfg)
    finally:
        conn.close()
    return counts


def import_evernote(cfg: Settings, path: Path) -> dict[str, int]:
    """Turn an .enex export into inbox notes, deduplicating by content."""
    notes = enex_importer.parse(path)
    imported = 0
    duplicates = 0

    for note in notes:
        text = url_reader.plain_text(note["content"]).strip()
        if not text:
            continue
        result = add_capture(
            cfg,
            text,
            source=f"evernote:{path.name}",
            tags=tuple(tag.lower() for tag in note["tags"]),
            title=note["title"],
            index=False,
        )
        if result["duplicate"]:
            duplicates += 1
        else:
            imported += 1

    conn = sqlite.connect(cfg.db_path)
    try:
        ingest(conn, cfg)
    finally:
        conn.close()

    return {"notes": len(notes), "imported": imported, "duplicates": duplicates}


def evaluate_entities(cfg: Settings, path: Path) -> dict:
    """Precision and recall of entity extraction on a labelled YAML file."""
    cases = yaml.safe_load(path.read_text(encoding="utf-8")) or []

    hits = 0
    predicted_total = 0
    expected_total = 0

    for case in cases:
        document = Document(
            text=str(case.get("text", "")),
            tags=tuple(case.get("tags", ())),
        )
        predicted = set(_entity_names(cfg, document))
        expected = {str(name).lower() for name in case.get("entities", [])}
        hits += len(predicted & expected)
        predicted_total += len(predicted)
        expected_total += len(expected)

    return {
        "precision": hits / predicted_total if predicted_total else 1.0,
        "recall": hits / expected_total if expected_total else 1.0,
        "cases": len(cases),
    }


# --------------------------------------------------------------- notes














def backlinks(conn, rel: str) -> list[dict]:
    key = core_links.normalise(rel)
    stem = Path(rel).stem.lower()
    return [
        {"src": row["src"], "alias": row["alias"]}
        for row in sqlite.links_to(conn, {key, stem})
    ]


def outgoing(conn, rel: str) -> list[dict]:
    return [
        {"dst": row["dst"], "anchor": row["anchor"], "alias": row["alias"]}
        for row in sqlite.links_from(conn, rel)
    ]


def broken_links(conn, cfg: Settings) -> list[dict]:
    keys: set[str] = set()
    for row in sqlite.all_files(conn):
        keys.add(core_links.normalise(row["path"]))
        keys.add(Path(row["path"]).stem.lower())

    return [
        {"src": row["src"], "dst": row["dst"]}
        for row in sqlite.all_links(conn)
        if row["dst"] not in keys
    ]


# ------------------------------------------------------------ proposals
def _signature(kind: str, payload: dict) -> str:
    body = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(f"{kind}:{body}".encode()).hexdigest()


def _add(
    conn, kind: str, payload: dict, evidence: list[str], model: str = ""
) -> bool:
    return sqlite.add_proposal(
        conn,
        _signature(kind, payload),
        kind,
        json.dumps(payload, ensure_ascii=False, sort_keys=True),
        json.dumps(evidence, ensure_ascii=False),
        model,
        _now(),
    )


def _already_linked(conn, left: str, right: str) -> bool:
    left_keys = {core_links.normalise(left), Path(left).stem.lower()}
    right_keys = {core_links.normalise(right), Path(right).stem.lower()}

    outgoing = {
        row["dst"] for row in sqlite.links_from(conn, left)
    } | {row["dst"] for row in sqlite.links_from(conn, right)}
    return bool(outgoing & (left_keys | right_keys))


def propose(conn, cfg: Settings) -> dict[str, int]:
    """Generate deterministic proposals: near-duplicate notes and missing links."""
    merges = 0
    links = 0

    files: list[tuple[str, int]] = []
    for row in sqlite.all_files(conn):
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
        if _add(
            conn,
            "link",
            {"src": source, "dst": target, "entity": row["entity"]},
            [source, target],
        ):
            links += 1

    conn.commit()
    return {"merges": merges, "links": links}


def proposals(conn) -> list[dict]:
    return [
        {
            "id": row["id"],
            "kind": row["kind"],
            "payload": json.loads(row["payload"]),
            "evidence": json.loads(row["evidence"]),
            "created": row["created"],
        }
        for row in sqlite.pending_proposals(conn)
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

    if kind == "research":
        return {"note": str(payload.get("note", "")), "kept": "review only"}

    return {"skipped": f"unknown kind {kind}"}


def accept_proposal(cfg: Settings, proposal_id: int) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        row = sqlite.proposal(conn, proposal_id)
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
        sqlite.set_proposal_status(conn, proposal_id, "accepted")
        conn.commit()
    finally:
        conn.close()

    return {"kind": row["kind"], "result": result}


def reject_proposal(cfg: Settings, proposal_id: int) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        sqlite.set_proposal_status(conn, proposal_id, "rejected")
        conn.commit()
    finally:
        conn.close()
    return {"rejected": proposal_id}


# -------------------------------------------------------- contradictions
CONTRADICTION_PROMPT = """Do these two statements contradict each other?

Reply with one word: YES if they cannot both be true, NO otherwise.
Two statements about different things, or one vague and one precise, are NO."""


def judge_contradiction(cfg: Settings, left: str, right: str) -> bool:
    answer = llm.chat(
        CONTRADICTION_PROMPT,
        f"A: {left}\n\nB: {right}",
        cfg,
        purpose="contradiction",
    )
    return answer.strip().lower().startswith("yes")


def contradictions(conn, cfg: Settings, limit: int = 20) -> list[dict]:
    """Ask the model about pairs of mentions of the same entity.

    Snippets are opening lines, not full notes: this finds contradictions that
    are stated near the top of a note. Deeper comparison belongs to the
    reading view.
    """
    rows = conn.execute(
        """
        SELECT e.name AS name, COUNT(m.id) AS total
        FROM entities e
        JOIN mentions m ON m.entity_id = e.id
        GROUP BY e.id
        HAVING total >= 2
        ORDER BY total DESC
        LIMIT 10
        """
    ).fetchall()

    found: list[dict] = []
    for row in rows:
        mentions = sqlite.entity_mentions(conn, row["name"])
        for index, first in enumerate(mentions):
            for second in mentions[index + 1 :]:
                if len(found) >= limit:
                    return found
                try:
                    if judge_contradiction(cfg, first["snippet"], second["snippet"]):
                        found.append(
                            {
                                "entity": row["name"],
                                "a": {"path": first["path"], "snippet": first["snippet"]},
                                "b": {"path": second["path"], "snippet": second["snippet"]},
                            }
                        )
                except Exception as exc:  # noqa: BLE001 - a model failure must not crash
                    log.warning("contradiction check failed: %s", exc)
                    return found
    return found


def evaluate_contradictions(cfg: Settings, path: Path) -> dict:
    cases = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    true_positive = false_positive = false_negative = 0

    for case in cases:
        predicted = judge_contradiction(cfg, str(case["a"]), str(case["b"]))
        expected = bool(case["contradiction"])
        if predicted and expected:
            true_positive += 1
        elif predicted and not expected:
            false_positive += 1
        elif not predicted and expected:
            false_negative += 1

    precision = (
        true_positive / (true_positive + false_positive)
        if true_positive + false_positive
        else 1.0
    )
    recall = (
        true_positive / (true_positive + false_negative)
        if true_positive + false_negative
        else 1.0
    )
    return {"precision": precision, "recall": recall, "cases": len(cases)}


# ----------------------------------------------------------- resurfacing


def note_viewed(conn, path: str) -> None:
    sqlite.record_view(conn, path, _now())
    conn.commit()


def related(conn, cfg: Settings, rel: str, k: int = 5) -> list[dict]:
    """Notes near this one by content, plus shared entities as a tie-breaker."""
    ids, matrix = _cache.load(conn, str(cfg.db_path))
    if len(ids) == 0:
        return []

    row = conn.execute("SELECT id FROM files WHERE path = ?", (rel,)).fetchone()
    if row is None:
        return []

    file_of = _cache.file_of
    by_file: dict[int, list[int]] = {}
    for index, chunk_id in enumerate(ids):
        by_file.setdefault(file_of[chunk_id], []).append(index)

    target = int(row["id"])
    if target not in by_file:
        return []

    def centroid(file_id: int) -> list[float]:
        return vectors.mean([matrix[index] for index in by_file[file_id]])

    target_centroid = centroid(target)

    entities_by_path: dict[str, set[str]] = {}
    for mention in conn.execute(
        "SELECT m.path AS path, e.name AS name FROM mentions m "
        "JOIN entities e ON e.id = m.entity_id"
    ).fetchall():
        entities_by_path.setdefault(mention["path"], set()).add(mention["name"])
    target_entities = entities_by_path.get(rel, set())

    paths = {
        int(item["id"]): item["path"]
        for item in conn.execute("SELECT id, path FROM files").fetchall()
    }

    scored: list[dict] = []
    for file_id in by_file:
        if file_id == target:
            continue
        path = paths.get(file_id)
        if path is None:
            continue

        similarity = vectors.cosine(target_centroid, [centroid(file_id)])[0]
        shared = target_entities & entities_by_path.get(path, set())
        bonus = 0.2 * (len(shared) / max(len(target_entities), 1))
        scored.append(
            {
                "path": path,
                "score": round(similarity + bonus, 4),
                "reason": (
                    f"shares {', '.join(sorted(shared))}" if shared else "similar content"
                ),
            }
        )

    scored.sort(key=lambda item: item["score"], reverse=True)
    return scored[:k]




















def add_saved_search(
    cfg: Settings, name: str, query: str, frequency: str = "off"
) -> dict:
    if frequency not in {"off", "daily", "weekly"}:
        raise EngramError("frequency must be off, daily or weekly")
    conn = sqlite.connect(cfg.db_path)
    try:
        sqlite.add_saved_search(conn, name, query, _now())
        sqlite.set_saved_frequency(conn, name, frequency)
        conn.commit()
    finally:
        conn.close()
    return {"name": name, "query": query, "frequency": frequency}


def saved_searches(cfg: Settings) -> list[dict]:
    conn = sqlite.connect(cfg.db_path)
    try:
        return [
            {
                "name": row["name"],
                "query": row["query"],
                "last_run": row["last_run"],
                "frequency": row["frequency"],
                "last_research": row["last_research"],
            }
            for row in sqlite.saved_searches(conn)
        ]
    finally:
        conn.close()


def remove_saved_search(cfg: Settings, name: str) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        removed = sqlite.remove_saved_search(conn, name)
        conn.commit()
    finally:
        conn.close()
    return {"removed": removed}


# ----------------------------------------------------------------- jobs
def _job_update(cfg: Settings, job_id: str, **fields) -> None:
    conn = sqlite.connect(cfg.db_path)
    try:
        with sqlite.writing(conn):
            sqlite.update_job(
                conn,
                job_id,
                _now(),
                status=fields.get("status"),
                counters=fields.get("counters"),
                error=fields.get("error"),
            )
    finally:
        conn.close()


def _run_reindex(cfg: Settings, job_id: str) -> None:
    try:
        conn = sqlite.connect(cfg.db_path)
        try:
            counters = ingest(conn, cfg)
        finally:
            conn.close()
        _job_update(cfg, job_id, status="done", counters=counters)
    except Exception as exc:  # noqa: BLE001 - the job reports, it does not crash
        log.warning("reindex job failed: %s", exc)
        _job_update(cfg, job_id, status="failed", error=str(exc))


def start_reindex(cfg: Settings) -> dict:
    job_id = uuid.uuid4().hex[:12]
    conn = sqlite.connect(cfg.db_path)
    try:
        with sqlite.writing(conn):
            sqlite.create_job(conn, job_id, "reindex", _now())
    finally:
        conn.close()

    found = job(cfg, job_id)
    threading.Thread(
        target=_run_reindex, args=(cfg, job_id), name=f"reindex-{job_id}", daemon=True
    ).start()
    return found if found is not None else {
        "id": job_id,
        "kind": "reindex",
        "status": "running",
        "counters": None,
        "error": None,
    }


def job(cfg: Settings, job_id: str) -> dict | None:
    conn = sqlite.connect(cfg.db_path)
    try:
        return sqlite.get_job(conn, job_id)
    finally:
        conn.close()


# ------------------------------------------------------------ streaming
def answer_stream(
    conn,
    cfg: Settings,
    question: str,
    k: int = 6,
    history: list[dict] | None = None,
):
    """Yield NDJSON-ready events: sources, deltas, then done or error."""
    hits = _search(conn, cfg, question, k=k)

    try:
        sqlite.log_query(conn, _now(), question, "answer", len(hits))
        conn.commit()
    except Exception as exc:  # noqa: BLE001
        log.warning("could not log the question: %s", exc)

    yield {
        "type": "sources",
        "sources": [
            {
                "n": index,
                "path": hit["path"],
                "heading": hit["heading"],
                "start": hit["start"],
                "end": hit["end"],
            }
            for index, hit in enumerate(hits, start=1)
        ],
    }

    if not hits:
        yield {"type": "delta", "text": core_prompt.NO_ANSWER}
        yield {"type": "done"}
        return

    prompt = core_prompt.build_prompt(
        question, hits, core_prompt.new_nonce(), history
    )
    if not _take_model_call():
        yield {
            "type": "error",
            "error": "This question used its model budget. Raise it in Settings.",
        }
        return
    try:
        for delta in llm.chat_stream(_answer_system(cfg), prompt, cfg):
            yield {"type": "delta", "text": delta}
    except Exception as exc:  # noqa: BLE001 - report, do not break the stream
        yield {"type": "error", "error": str(exc)}
        return

    yield {"type": "done"}


# ------------------------------------------------------------ feedback
def record_feedback(conn, question: str, useful: bool, sources: list) -> None:
    sqlite.add_feedback(
        conn, _now(), question, useful, json.dumps(sources, ensure_ascii=False)
    )
    conn.commit()


def feedback_questions(conn) -> list[dict]:
    """Useful answers become candidate real eval questions."""
    questions: list[dict] = []
    for row in sqlite.useful_questions(conn):
        sources = json.loads(row["sources"]) or []
        if not sources:
            continue
        questions.append(
            {"q": row["question"], "expect": str(sources[0].get("path", ""))}
        )
    return questions


# ------------------------------------------------------------ verifying
VERIFY_PROMPT = """You check whether an answer is supported by its sources.

List the sentences that are NOT supported by the sources, one per line,
copied exactly. If every sentence is supported, reply with the single word NONE.
Do not explain."""


def verify_answer(cfg: Settings, answer: str, hits: list[dict]) -> dict:
    sources = "\n\n".join(
        f"[{index}] {hit['text'][:800]}"
        for index, hit in enumerate(hits, start=1)
    )
    reply = llm.chat(
        VERIFY_PROMPT,
        f"Answer:\n{answer}\n\nSources:\n{sources}",
        cfg,
        purpose="verify",
    )

    if reply.strip().upper().startswith("NONE"):
        return {"unsupported": []}

    lines = [line.strip(" -•\t") for line in reply.splitlines() if line.strip()]
    return {"unsupported": lines[:10]}


# ------------------------------------------------------------ extracting
EXTRACT_PROMPT = """Extract the requested fields from the passage.

Reply with JSON only, one object with exactly these keys: {keys}.
Each value must be a short quote from the passage, or "N/A" when absent."""


def _first_json(text: str) -> dict:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return {}
    try:
        value = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def extract_table(cfg: Settings, paths: list[str], columns: list[str]) -> dict:
    rows: list[dict] = []
    for path in paths:
        try:
            document = read_document(cfg.vault / path)
        except OSError:
            continue

        answer = llm.chat(
            EXTRACT_PROMPT.format(keys=", ".join(columns)),
            f"Passage:\n{document.text[:4000]}",
            cfg,
            purpose="extract",
        )
        values = _first_json(answer)
        rows.append(
            {
                "path": path,
                "values": {
                    column: str(values.get(column, "N/A"))[:300] for column in columns
                },
            }
        )

    return {"columns": columns, "rows": rows}




# ---------------------------------------------------------------- tags




# ------------------------------------------------------------ timeline
def timeline(conn, cfg: Settings, tag: str | None = None) -> list[dict]:
    rows = conn.execute(
        """
        SELECT f.path, COALESCE(f.created, '') AS created, f.mtime
        FROM files f
        WHERE ? IS NULL OR EXISTS (
            SELECT 1 FROM tags t WHERE t.file_id = f.id AND t.tag = ?
        )
        ORDER BY COALESCE(f.created, '') DESC, f.path
        """,
        (tag, tag),
    ).fetchall()

    months: dict[str, list[dict]] = {}
    for row in rows:
        stamp = row["created"][:10] or datetime.fromtimestamp(
            row["mtime"], UTC
        ).date().isoformat()
        months.setdefault(stamp[:7], []).append(
            {"path": row["path"], "date": stamp}
        )

    return [
        {"month": month, "items": items}
        for month, items in sorted(months.items(), reverse=True)
    ]


# ----------------------------------------------------------------- graph
def graph(conn, cfg: Settings, limit: int = 1500) -> dict:
    """Notes and their links, resolved to paths and capped for the client."""
    if not cfg.graph:
        return {"disabled": True, "nodes": [], "edges": []}

    keys, paths = _link_index(conn)
    nodes = paths[:limit]
    known = set(nodes)

    edges: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for link in sqlite.all_links(conn):
        target = keys.get(link["dst"])
        if target is None or target not in known or link["src"] not in known:
            continue
        pair = (link["src"], target)
        if pair in seen:
            continue
        seen.add(pair)
        edges.append({"source": pair[0], "target": pair[1]})

    return {"disabled": False, "nodes": nodes, "edges": edges[:4000]}


# ------------------------------------------------------------ highlights




def add_highlight(
    cfg: Settings,
    rel: str,
    quote: str,
    comment: str = "",
    start_off: int | None = None,
    end_off: int | None = None,
    color: str = "amber",
    page: int | None = None,
    rects: list[dict] | None = None,
) -> dict:
    """Record a highlight. The note is not rewritten."""
    text = quote.strip()
    if not text:
        raise EngramError("select a passage first")

    target = resolve_note(cfg, rel)
    if not target.is_file():
        raise EngramError(f"not found: {rel}")

    conn = sqlite.connect(cfg.db_path)
    try:
        highlight_id = sqlite.add_highlight(
            conn,
            rel,
            text[:2000],
            start_off,
            end_off,
            comment.strip()[:2000],
            _now(),
            color=color or "amber",
            page=page,
            rects=json.dumps(rects) if rects else None,
        )
        _index_highlight(conn, cfg, rel, highlight_id, text, comment)
        conn.commit()
    finally:
        conn.close()
    return {"id": highlight_id, "path": rel}


def list_highlights(conn, rel: str) -> list[dict]:
    return [
        {
            "id": row["id"],
            "path": row["path"],
            "quote": row["quote"],
            "comment": row["comment"],
            "start_off": row["start_off"],
            "end_off": row["end_off"],
            "created": row["created"],
            "color": row["color"],
            "orphaned": bool(row["orphaned"]),
            "page": row["page"],
            "rects": json.loads(row["rects"]) if row["rects"] else [],
        }
        for row in sqlite.highlights_for(conn, rel)
    ]


def remove_highlight(cfg: Settings, highlight_id: int) -> dict:
    conn = sqlite.connect(cfg.db_path)
    try:
        chunk = sqlite.chunk_for_highlight(conn, highlight_id)
        if chunk is not None:
            sqlite.delete_chunk(conn, int(chunk["id"]))
        removed = sqlite.delete_highlight(conn, highlight_id)
        conn.commit()
    finally:
        conn.close()
    if not removed:
        raise EngramError(f"no highlight {highlight_id}")
    return {"deleted": highlight_id}


# ------------------------------------------------------- link explorer
def _link_index(conn) -> tuple[dict[str, str], list[str]]:
    rows = sqlite.all_files(conn)
    keys: dict[str, str] = {}
    for row in rows:
        keys.setdefault(Path(row["path"]).stem.lower(), row["path"])
        keys.setdefault(core_links.normalise(row["path"]), row["path"])
    return keys, [row["path"] for row in rows]


def neighbourhood(
    conn, cfg: Settings, rel: str, depth: int = 2, limit: int = 200
) -> dict:
    """The note's links up to `depth` hops, capped for the explorer."""
    if not cfg.graph:
        return {"disabled": True, "center": rel, "nodes": [], "edges": []}

    keys, paths = _link_index(conn)
    if rel not in paths:
        raise EngramError(f"not found: {rel}")

    adjacency: dict[str, set[str]] = {}
    for link in sqlite.all_links(conn):
        target = keys.get(link["dst"])
        source = link["src"]
        if target is None or target == source:
            continue
        adjacency.setdefault(source, set()).add(target)
        adjacency.setdefault(target, set()).add(source)

    hops: dict[str, int] = {rel: 0}
    frontier = [rel]
    for step in range(1, max(depth, 0) + 1):
        following: list[str] = []
        for node in frontier:
            for neighbour in sorted(adjacency.get(node, ())):
                if neighbour in hops or len(hops) >= limit:
                    continue
                hops[neighbour] = step
                following.append(neighbour)
        frontier = following
        if not frontier or len(hops) >= limit:
            break

    nodes = [
        {"path": path, "depth": hops[path]}
        for path in sorted(hops, key=lambda item: (hops[item], item))
    ]
    edges = [
        {"source": source, "target": target}
        for source, targets in sorted(adjacency.items())
        if source in hops
        for target in sorted(targets)
        if target in hops and source < target
    ]
    return {"disabled": False, "center": rel, "nodes": nodes, "edges": edges}


# --------------------------------------------------------- bulk actions






# ---------------------------------------------------- typed properties
















# ------------------------------------------------------------- uploads
ATTACHMENT_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".pdf",
    ".mp3",
    ".m4a",
    ".wav",
    ".webm",
    ".ogg",
    ".zip",
}
NOTE_SUFFIXES = {".md", ".markdown", ".txt"}
NOTE_UPLOAD_LIMIT = 10 * 1024 * 1024
ATTACHMENT_LIMIT = 25 * 1024 * 1024


def safe_filename(name: str) -> str:
    """A file name that cannot escape its folder or upset Windows."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", Path(name).name).strip(".-")
    cleaned = cleaned[:80]
    return cleaned or "upload"


def _unique_note_path(cfg: Settings, name: str) -> str:
    stem = Path(name).stem or "capture"
    slug = _slug(stem)[:60] or "capture"
    stamp = datetime.now(UTC).astimezone().date().isoformat()
    base = f"inbox/{stamp}-{slug}"
    candidate = f"{base}.md"
    counter = 2
    while (cfg.vault / candidate).exists():
        candidate = f"{base}-{counter}.md"
        counter += 1
    return candidate


def upload_note(cfg: Settings, filename: str, data: bytes) -> dict:
    """A dropped markdown/text file becomes an indexed inbox note."""
    if len(data) > NOTE_UPLOAD_LIMIT:
        raise EngramError("the note is larger than 10 MB")
    name = safe_filename(filename)
    if Path(name).suffix.lower() not in NOTE_SUFFIXES:
        raise EngramError(f"cannot capture {name} as a note")

    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("utf-8", errors="replace")

    rel = _unique_note_path(cfg, name)
    if frontmatter.split(text)[0]:
        content = text
    else:
        content = _front_matter(
            datetime.now(UTC).astimezone().isoformat(timespec="seconds"),
            f"upload:{name}",
            (),
        )
        if not text.lstrip().startswith("#"):
            content += f"# {Path(name).stem}\n\n"
        content += text.strip() + "\n"

    write_note(cfg, rel, content)
    return {"path": rel, "kind": "note"}


def save_attachment(cfg: Settings, filename: str, data: bytes) -> dict:
    """Images and files go to vault/attachments/, deduplicated by content."""
    if len(data) > ATTACHMENT_LIMIT:
        raise EngramError("the file is larger than 25 MB")
    name = safe_filename(filename)
    suffix = Path(name).suffix.lower()
    if suffix not in ATTACHMENT_SUFFIXES:
        raise EngramError(f"file type not allowed: {suffix or 'none'}")

    digest = hashlib.sha256(data).hexdigest()
    folder = cfg.vault / "attachments"
    folder.mkdir(parents=True, exist_ok=True)

    for existing in folder.glob(f"{digest[:8]}-*"):
        return {
            "path": "attachments/" + existing.name,
            "kind": "attachment",
            "duplicate": True,
        }

    target_name = f"{digest[:8]}-{name}"
    (folder / target_name).write_bytes(data)
    return {
        "path": "attachments/" + target_name,
        "kind": "attachment",
        "duplicate": False,
    }


def attachment_file(cfg: Settings, rel: str) -> Path:
    """Resolve an attachment path; anything outside attachments/ is rejected."""
    folder = (cfg.vault / "attachments").resolve()
    target = (cfg.vault / rel).resolve()
    if target != folder and folder not in target.parents:
        raise EngramError("not an attachment")
    if not target.is_file():
        raise EngramError(f"not found: {rel}")
    return target


# --------------------------------------------------------- url capture
def capture_url(cfg: Settings, url: str, tags: tuple[str, ...] = ()) -> dict:
    """Fetch a page (SSRF-guarded) and capture its readable text."""
    title, text = url_reader.fetch(url)
    return add_capture(cfg, text, source=url, tags=tags, title=title)


# ---------------------------------------------------------- settings


# --------------------------------------------------------------- ops
def _reachable(base: str, key: str, timeout: float = 2.0) -> bool:
    request = urllib.request.Request(
        base.rstrip("/") + "/models",
        headers={"Authorization": f"Bearer {key}"} if key else {},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return 200 <= response.status < 300
    except Exception:  # noqa: BLE001 - readiness is a yes/no
        return False


def readyz(conn, cfg: Settings) -> dict:
    checks: dict[str, bool] = {}
    checks["vault"] = cfg.vault.is_dir()
    checks["index"] = cfg.db_path.is_file()
    try:
        counts = dict(sqlite.counts(conn))
        checks["schema"] = True
    except Exception:  # noqa: BLE001
        counts = {"files": 0, "chunks": 0}
        checks["schema"] = False

    if cfg.embed_backend in {"api", "local"}:
        checks["model"] = _reachable(cfg.embed_base_url, cfg.embed_api_key)
    else:
        checks["model"] = True

    return {
        "ready": all(checks.values()),
        "checks": checks,
        "files": counts.get("files", 0),
        "passages": counts.get("chunks", 0),
    }


# ------------------------------------------------------------- highlights

# Deprecated Python names. The HTTP aliases live in the routers and point at
# the same handlers; these keep older imports working.
annotate = add_highlight
list_annotations = list_highlights
remove_annotation = remove_highlight
reanchor_annotations = reanchor_highlights


# -------------------------------------------------------- readwise import


# ------------------------------------------------------------ audio import
AUDIO_SUFFIXES = {".m4a", ".mp3", ".wav", ".webm", ".ogg", ".flac"}


def import_audio_data(
    cfg: Settings,
    filename: str,
    data: bytes,
    title: str | None = None,
    tags: tuple[str, ...] = (),
) -> dict:
    from .providers import llm

    suffix = Path(filename).suffix.lower()
    if suffix not in AUDIO_SUFFIXES:
        raise EngramError("audio must be m4a, mp3, wav, webm, ogg or flac")
    if len(data) > ATTACHMENT_LIMIT:
        raise EngramError("the recording is larger than 25 MB")
    text = llm.transcribe(data, filename, cfg)
    if not text:
        raise EngramError("the recording had no speech")
    return add_capture(
        cfg,
        text,
        source=f"audio:{filename}",
        tags=tags,
        title=title or Path(filename).stem,
    )


def import_audio(
    cfg: Settings,
    source: Path,
    title: str | None = None,
    tags: tuple[str, ...] = (),
) -> dict:
    """Transcribe a recording and put the text in the inbox."""
    if source.suffix.lower() not in AUDIO_SUFFIXES:
        raise EngramError("audio must be m4a, mp3, wav, webm, ogg or flac")
    return import_audio_data(
        cfg, source.name, source.read_bytes(), title=title, tags=tags
    )


RESEARCH_DIR = "notes/research/"


def run_research(
    cfg: Settings, name: str | None = None, force: bool = False
) -> list[dict]:
    """Run due saved searches and write one review note of genuinely new hits."""
    conn = sqlite.connect(cfg.db_path)
    written: list[dict] = []
    try:
        now = datetime.now(UTC)
        for row in sqlite.saved_searches(conn):
            if name and row["name"] != name:
                continue
            frequency = row["frequency"] or "off"
            if frequency == "off":
                continue
            if not force and row["last_research"]:
                try:
                    elapsed = now - datetime.fromisoformat(row["last_research"])
                except ValueError:
                    elapsed = timedelta(days=99)
                if elapsed.days < (1 if frequency == "daily" else 7):
                    continue

            hits = _search(conn, cfg, row["query"], k=12)
            seen = sqlite.research_seen(conn, row["query"])
            fresh = [
                hit
                for hit in hits
                if hit["path"] not in seen
                and not hit["path"].startswith((RESEARCH_DIR, "notes/digest/"))
            ]
            if not fresh:
                sqlite.touch_research(conn, int(row["id"]), _now())
                conn.commit()
                continue

            day = now.date().isoformat()
            slug = _slug(row["name"])[:40]
            rel = f"{RESEARCH_DIR}{day}-{slug}.md"
            lines = [
                f"# Research: {row['name']}",
                "",
                f"Query: `{row['query']}`",
                "",
                f"New on {day}:",
                "",
            ]
            for hit in fresh:
                stem = Path(hit["path"]).with_suffix("").as_posix()
                snippet = hit["text"].replace("\n", " ")[:160]
                lines.append(f"- [[{stem}]] — {snippet}")
                sqlite.mark_research_seen(conn, row["query"], hit["path"], _now())
            content = (
                "---\n"
                + yaml.safe_dump(
                    {
                        "created": _now(),
                        "query": row["query"],
                        "frequency": frequency,
                        "tags": ["research"],
                    },
                    allow_unicode=True,
                    sort_keys=False,
                ).rstrip()
                + "\n---\n"
                + "\n".join(lines)
                + "\n"
            )
            conn.commit()
            write_note(cfg, rel, content)
            sqlite.touch_research(conn, int(row["id"]), _now())
            _add(
                conn,
                "research",
                {
                    "name": row["name"],
                    "query": row["query"],
                    "note": rel,
                    "items": [hit["path"] for hit in fresh],
                },
                [hit["path"] for hit in fresh],
            )
            conn.commit()
            written.append({"name": row["name"], "path": rel, "items": len(fresh)})
    finally:
        conn.close()
    return written

# Facade: keep the old import location working while code lives in application/.
from .application import notes as _notes  # noqa: E402
from .application.backup import backup, restore  # noqa: E402, F401
from .application.clock import now as now  # noqa: E402, F401
from .application.digest import (  # noqa: E402, F401
    DIGEST_DIR,  # noqa: E402, F401
    _active_projects,  # noqa: E402, F401
    _digest_paths,  # noqa: E402, F401
    _on_this_day,  # noqa: E402, F401
    _open_tasks,  # noqa: E402, F401
    _saved_matches,  # noqa: E402, F401
    _serendipity,  # noqa: E402, F401
    render_digest,
    write_digest,
)
from .application.digest import digest as _digest  # noqa: E402, F401
from .application.export import (  # noqa: E402, F401
    export_digest,
    export_note,
    export_vault_bytes,
)
from .application.health import health, model_usage  # noqa: E402, F401
from .application.index import (  # noqa: E402, F401
    _CHECKED,
    ENTITY_PROMPT,
    EXCLUDED_PARTS,
    STARTER_NOTE,
    _ingest,  # noqa: E402, F401
    ensure_vault,
)
from .application.index import INGEST_LOCK as _INGEST_LOCK  # noqa: E402, F401
from .application.index import check_model as _check_model  # noqa: E402, F401
from .application.index import ensure_model as _ensure_model  # noqa: E402, F401
from .application.index import floor_score as _floor  # noqa: E402, F401
from .application.index import index_file as _index_path  # noqa: E402, F401
from .application.index import model_key as _model_key  # noqa: E402, F401
from .application.index import record_event as _record_event  # noqa: E402, F401
from .application.index import refresh_salience as _refresh_salience  # noqa: E402, F401
from .application.notes import (  # noqa: E402, F401
    _remember_undo,
    bulk_notes,
    rename_note,
    restore_revision,
    set_property,
    set_tags,
    trashed,
    undelete,
    undo_bulk,
)
from .application.properties import (  # noqa: E402, F401
    _migrate_property,
    note_list,
    parse_property_filters,
    properties_of,
    property_schema,
    save_property_schema,
    schema_path,
)
from .application.reading import (  # noqa: E402, F401
    add_review,
    answer_review,
    due_reviews,
    export_highlight,
    highlight_all,
    highlight_to_note,
    import_readwise,
    pdf_file,
    pdf_pages,
    reading_items,
    save_reading,
    set_reading_status,
)
from .application.search import (  # noqa: E402, F401
    _MODEL_STATE,
    VectorCache,
    _as_matrix,
    _search_variants,
    cache,
    matches,
    search,
)
from .application.search import start_model_query as _start_model_query  # noqa: E402, F401
from .application.settings import (  # noqa: E402, F401
    _settings_event,
    export_settings,
    import_settings,
    reset_all_settings,
    reset_setting,
    settings_described,
    settings_impact,
    test_connection,
    update_settings,
)
from .core.text.properties import flat_values as _flat_values  # noqa: E402, F401
from .core.text.properties import property_rows as _property_rows  # noqa: E402, F401
from .core.text.slug import _SLUG  # noqa: E402, F401

history = _notes.history
tags = _notes.tags
digest = _digest
