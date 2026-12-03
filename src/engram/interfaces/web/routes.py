"""JSON API surface, independent of the HTTP plumbing around it."""

from __future__ import annotations

import hashlib
from contextlib import closing
from datetime import UTC, datetime
from urllib.parse import parse_qs

from ... import api
from ...config import Settings
from ...parse import frontmatter
from ...providers import llm
from ...settings_registry import SECRET_KEYS
from ...store import sqlite
from . import openapi


def _conn(cfg: Settings):
    return sqlite.connect(cfg.db_path)


def get(cfg: Settings, path: str, query: str) -> tuple[int, object]:
    if path == "/api/stats":
        with closing(_conn(cfg)) as conn:
            return 200, api.stats(conn, cfg)

    if path == "/api/search":
        question = (parse_qs(query).get("q") or [""])[0].strip()
        if not question:
            return 200, {"items": []}
        with closing(_conn(cfg)) as conn:
            try:
                hits = api.search(conn, cfg, question, k=cfg.results_per_page)
            except RuntimeError as exc:
                return 200, {"items": [], "error": str(exc)}
        for hit in hits:
            hit["text"] = hit["text"][:2000]
        return 200, {"items": hits}

    if path == "/api/digest":
        with closing(_conn(cfg)) as conn:
            return 200, api.digest(conn, cfg)

    if path == "/api/related":
        rel = (parse_qs(query).get("path") or [""])[0].strip()
        if not rel:
            return 400, {"error": "missing path"}
        with closing(_conn(cfg)) as conn:
            return 200, {"items": api.related(conn, cfg, rel)}

    if path == "/api/note":
        rel = (parse_qs(query).get("path") or [""])[0].strip()
        if not rel:
            return 400, {"error": "missing path"}
        try:
            target = api.resolve_note(cfg, rel)
        except RuntimeError as exc:
            return 400, {"error": str(exc)}
        if not target.is_file():
            return 404, {"error": "not found"}
        try:
            data = target.read_bytes()
        except OSError:
            return 500, {"error": "cannot read the note"}
        raw = data.decode("utf-8", errors="replace")
        meta, body = frontmatter.split(raw)
        return 200, {
            "path": rel,
            "text": body[:200_000],
            "raw": raw[:200_000],
            "sha": hashlib.sha256(data).hexdigest(),
            "modified": datetime.fromtimestamp(
                target.stat().st_mtime, UTC
            ).isoformat(timespec="seconds"),
            "tags": list(frontmatter.tags_of(meta)),
            "title": str(meta.get("title") or ""),
            "url": str(meta.get("url") or ""),
            "author": str(meta.get("author") or ""),
            "status": str(meta.get("status") or ""),
        }

    if path == "/api/links":
        rel = (parse_qs(query).get("path") or [""])[0].strip()
        if not rel:
            return 400, {"error": "missing path"}
        with closing(_conn(cfg)) as conn:
            return 200, {
                "backlinks": api.backlinks(conn, rel),
                "outgoing": api.outgoing(conn, rel),
            }

    if path == "/api/tags":
        with closing(_conn(cfg)) as conn:
            return 200, {"items": api.tags(conn)}

    if path == "/api/timeline":
        tag = (parse_qs(query).get("tag") or [""])[0].strip() or None
        with closing(_conn(cfg)) as conn:
            return 200, {"months": api.timeline(conn, cfg, tag)}

    if path == "/api/graph":
        with closing(_conn(cfg)) as conn:
            return 200, api.graph(conn, cfg)

    if path == "/api/neighbourhood":
        rel = (parse_qs(query).get("path") or [""])[0].strip()
        if not rel:
            return 400, {"error": "missing path"}
        with closing(_conn(cfg)) as conn:
            try:
                return 200, api.neighbourhood(conn, cfg, rel)
            except RuntimeError as exc:
                return 404, {"error": str(exc)}

    if path == "/api/annotations":
        rel = (parse_qs(query).get("path") or [""])[0].strip()
        if not rel:
            return 400, {"error": "missing path"}
        with closing(_conn(cfg)) as conn:
            return 200, {"items": api.list_annotations(conn, rel)}

    if path == "/api/notes/list":
        params = parse_qs(query)
        where = (params.get("where") or [""])[0]
        sort = (params.get("sort") or ["path"])[0]
        with closing(_conn(cfg)) as conn:
            return 200, api.note_list(
                conn, cfg, api.parse_property_filters(where), sort
            )

    if path == "/api/properties":
        rel = (parse_qs(query).get("path") or [""])[0].strip()
        if not rel:
            return 400, {"error": "missing path"}
        with closing(_conn(cfg)) as conn:
            return 200, api.properties_of(conn, cfg, rel)

    if path == "/api/schema":
        return 200, {"properties": api.property_schema(cfg)}

    if path == "/api/settings":
        return 200, api.settings_described(cfg)

    if path == "/api/settings/impact":
        keys = [
            item
            for item in (parse_qs(query).get("keys") or [""])[0].split(",")
            if item.strip()
        ]
        return 200, {"items": api.settings_impact(cfg, keys)}

    if path == "/api/settings/export":
        return 200, api.export_settings(cfg)

    if path == "/api/health":
        with closing(_conn(cfg)) as conn:
            return 200, api.health(conn, cfg)

    if path == "/api/usage":
        days = int((parse_qs(query).get("days") or ["30"])[0] or 30)
        with closing(_conn(cfg)) as conn:
            return 200, api.model_usage(conn, min(max(days, 1), 365))

    if path == "/api/openapi.json":
        return 200, openapi.document()

    if path == "/api/export/note":
        params = parse_qs(query)
        rel = (params.get("path") or [""])[0].strip()
        if not rel:
            return 400, {"error": "missing path"}
        as_html = (params.get("format") or ["md"])[0] == "html"
        try:
            return 200, api.export_note(cfg, rel, as_html=as_html)
        except RuntimeError as exc:
            return 404, {"error": str(exc)}

    if path == "/api/export/digest":
        return 200, api.export_digest(cfg)

    if path == "/api/reading":
        with closing(_conn(cfg)) as conn:
            return 200, {"items": api.reading_items(conn, cfg)}

    if path == "/api/highlights":
        q = (parse_qs(query).get("q") or [""])[0]
        with closing(_conn(cfg)) as conn:
            return 200, {"items": api.highlight_all(conn, q)}

    if path == "/api/highlights/export":
        raw = (parse_qs(query).get("id") or [""])[0]
        try:
            return 200, api.export_highlight(cfg, int(raw))
        except (RuntimeError, ValueError) as exc:
            return 404, {"error": str(exc)}

    if path == "/api/pdf":
        rel = (parse_qs(query).get("path") or [""])[0].strip()
        if not rel:
            return 400, {"error": "missing path"}
        try:
            return 200, api.pdf_pages(cfg, rel)
        except RuntimeError as exc:
            return 400, {"error": str(exc)}

    if path == "/api/reviews/due":
        raw = (parse_qs(query).get("limit") or ["20"])[0]
        with closing(_conn(cfg)) as conn:
            return 200, {"items": api.due_reviews(conn, limit=int(raw or 20))}

    if path.startswith("/api/jobs/"):
        job_id = path.rsplit("/", 1)[-1]
        found = api.job(job_id)
        if found is None:
            return 404, {"error": "no such job"}
        return 200, found

    return 404, {"error": "not found"}


def _safe_changes(changes: dict) -> dict:
    return {
        key: (
            {"from": "(set)", "to": "(set)"} if key in SECRET_KEYS else value
        )
        for key, value in changes.items()
    }


def post(cfg: Settings, path: str, body: dict) -> tuple[int, object]:
    if path == "/api/ask":
        question = (body.get("q") or "").strip()
        if not question:
            return 400, {"error": "empty question"}
        with closing(_conn(cfg)) as conn:
            try:
                return 200, api.answer(
                    conn, cfg, question, history=body.get("history")
                )
            except RuntimeError as exc:
                return 200, {"error": str(exc)}

    if path == "/api/notes":
        content = str(body.get("content") or "").strip()
        if not content:
            return 400, {"error": "empty content"}
        target = body.get("path")
        if target:
            try:
                return 200, api.write_note(
                    cfg, str(target), content, body.get("expected_sha")
                )
            except RuntimeError as exc:
                return 409, {"error": str(exc)}
        return 200, api.add_capture(
            cfg,
            content,
            source="answer",
            tags=tuple(body.get("tags") or ()),
        )

    if path == "/api/feedback":
        question = str(body.get("q") or "").strip()
        if not question:
            return 400, {"error": "empty question"}
        with closing(_conn(cfg)) as conn:
            api.record_feedback(
                conn,
                question,
                bool(body.get("useful")),
                body.get("sources") or [],
            )
        return 200, {"ok": True}

    if path == "/api/verify":
        question = str(body.get("q") or "").strip()
        answer = str(body.get("answer") or "").strip()
        if not question or not answer:
            return 400, {"error": "question and answer are required"}
        with closing(_conn(cfg)) as conn:
            hits = api.search(conn, cfg, question, k=6)
        try:
            return 200, api.verify_answer(cfg, answer, hits)
        except RuntimeError as exc:
            return 200, {"unsupported": [], "error": str(exc)}

    if path == "/api/extract":
        paths = [str(item) for item in (body.get("paths") or [])]
        columns = [
            str(item).strip()
            for item in (body.get("columns") or [])
            if str(item).strip()
        ]
        if not paths or not columns:
            return 400, {"error": "paths and columns are required"}
        try:
            return 200, api.extract_table(cfg, paths[:10], columns[:6])
        except RuntimeError as exc:
            return 200, {"columns": columns, "rows": [], "error": str(exc)}

    if path == "/api/notes/rename":
        old = str(body.get("from") or "").strip()
        new = str(body.get("to") or "").strip()
        if not old or not new:
            return 400, {"error": "from and to are required"}
        try:
            return 200, api.rename_note(cfg, old, new)
        except RuntimeError as exc:
            return 409, {"error": str(exc)}

    if path == "/api/notes/delete":
        target = str(body.get("path") or "").strip()
        if not target:
            return 400, {"error": "missing path"}
        try:
            return 200, api.delete_note(cfg, target)
        except RuntimeError as exc:
            return 404, {"error": str(exc)}

    if path == "/api/notes/tags":
        target = str(body.get("path") or "").strip()
        tags = [str(tag) for tag in (body.get("tags") or [])]
        if not target:
            return 400, {"error": "missing path"}
        try:
            return 200, api.set_tags(cfg, target, tags)
        except RuntimeError as exc:
            return 409, {"error": str(exc)}

    if path == "/api/annotations":
        target = str(body.get("path") or "").strip()
        quote = str(body.get("quote") or "").strip()
        if not target or not quote:
            return 400, {"error": "path and quote are required"}
        start = body.get("start")
        end = body.get("end")
        try:
            return 200, api.annotate(
                cfg,
                target,
                quote,
                str(body.get("comment") or ""),
                int(start) if isinstance(start, int) else None,
                int(end) if isinstance(end, int) else None,
                color=str(body.get("color") or "amber"),
                page=int(body["page"]) if isinstance(body.get("page"), int) else None,
                rects=body.get("rects") if isinstance(body.get("rects"), list) else None,
            )
        except RuntimeError as exc:
            return 409, {"error": str(exc)}

    if path == "/api/annotations/delete":
        try:
            return 200, api.remove_annotation(cfg, int(body.get("id") or 0))
        except (RuntimeError, TypeError, ValueError) as exc:
            return 404, {"error": str(exc)}

    if path == "/api/notes/bulk":
        action = str(body.get("action") or "").strip()
        paths = [str(item) for item in (body.get("paths") or [])]
        try:
            return 200, api.bulk_notes(
                cfg, action, paths, str(body.get("value") or "")
            )
        except RuntimeError as exc:
            return 409, {"error": str(exc)}

    if path == "/api/notes/undo":
        token = str(body.get("undo") or "").strip()
        if not token:
            return 400, {"error": "missing undo token"}
        try:
            return 200, api.undo_bulk(cfg, token)
        except RuntimeError as exc:
            return 409, {"error": str(exc)}

    if path == "/api/notes/property":
        target = str(body.get("path") or "").strip()
        name = str(body.get("name") or "").strip()
        if not target or not name:
            return 400, {"error": "path and name are required"}
        try:
            return 200, api.set_property(cfg, target, name, body.get("value"))
        except RuntimeError as exc:
            return 409, {"error": str(exc)}

    if path == "/api/schema":
        items = body.get("properties")
        if not isinstance(items, list):
            return 400, {"error": "properties must be a list"}
        try:
            return 200, api.save_property_schema(cfg, items)
        except RuntimeError as exc:
            return 409, {"error": str(exc)}

    if path == "/api/capture/url":
        target = str(body.get("url") or "").strip()
        if not target:
            return 400, {"error": "missing url"}
        capture_tags = tuple(
            str(tag).strip().lower()
            for tag in body.get("tags") or []
            if str(tag).strip()
        )
        try:
            return 200, api.capture_url(cfg, target, capture_tags)
        except RuntimeError as exc:
            return 200, {"error": str(exc)}

    if path == "/api/settings":
        values = body.get("values")
        if not isinstance(values, dict) or not values:
            return 400, {"error": "no changes"}
        try:
            result = api.update_settings(
                cfg, values, surface=str(body.get("surface") or "web")
            )
        except RuntimeError as exc:
            return 400, {"error": str(exc)}
        return 200, {
            **result,
            "changes": _safe_changes(result["changes"]),
            "settings": api.settings_described(cfg)["settings"],
        }

    if path == "/api/settings/reset":
        key = str(body.get("key") or "").strip()
        if not key:
            return 400, {"error": "missing key"}
        try:
            result = api.reset_setting(cfg, key)
        except RuntimeError as exc:
            return 400, {"error": str(exc)}
        return 200, {
            **result,
            "settings": api.settings_described(cfg)["settings"],
        }

    if path == "/api/settings/reset-all":
        if not body.get("confirm"):
            return 400, {"error": "confirmation is required"}
        return 200, api.reset_all_settings(cfg)

    if path == "/api/settings/import":
        text = str(body.get("text") or "")
        if not text.strip():
            return 400, {"error": "the file is empty"}
        try:
            result = api.import_settings(cfg, text)
        except RuntimeError as exc:
            return 400, {"error": str(exc)}
        return 200, {
            **result,
            "changes": _safe_changes(result["changes"]),
            "settings": api.settings_described(cfg)["settings"],
        }

    if path == "/api/settings/test":
        service = str(body.get("service") or "answers")
        try:
            return 200, api.test_connection(cfg, service)
        except RuntimeError as exc:
            return 400, {"error": str(exc)}

    if path == "/api/jobs/reindex":
        return 202, api.start_reindex(cfg)

    if path == "/api/reading":
        url = str(body.get("url") or "").strip()
        if not url:
            return 400, {"error": "missing url"}
        try:
            return 200, api.save_reading(cfg, url, str(body.get("author") or ""))
        except RuntimeError as exc:
            return 200, {"error": str(exc)}

    if path == "/api/reading/status":
        target = str(body.get("path") or "").strip()
        status = str(body.get("status") or "").strip()
        if not target:
            return 400, {"error": "missing path"}
        try:
            return 200, api.set_reading_status(cfg, target, status)
        except RuntimeError as exc:
            return 409, {"error": str(exc)}

    if path == "/api/highlights/note":
        try:
            return 200, api.highlight_to_note(cfg, int(body.get("id") or 0))
        except (RuntimeError, ValueError) as exc:
            return 409, {"error": str(exc)}

    if path == "/api/reviews":
        try:
            return 200, api.add_review(cfg, int(body.get("annotation_id") or 0))
        except (RuntimeError, ValueError) as exc:
            return 409, {"error": str(exc)}

    if path == "/api/reviews/answer":
        try:
            return 200, api.answer_review(
                cfg,
                int(body.get("id") or 0),
                str(body.get("result") or ""),
            )
        except (RuntimeError, ValueError) as exc:
            return 409, {"error": str(exc)}

    return 404, {"error": "not found"}


def upload(cfg: Settings, files: list[dict]) -> tuple[int, object]:
    """Handle dropped files: notes go to inbox/, other types to attachments/."""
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
    return 200, {"files": results}


def transcribe_and_capture(
    cfg: Settings, filename: str, data: bytes
) -> tuple[int, object]:
    if not data:
        return 400, {"error": "empty recording"}
    try:
        text = llm.transcribe(data, filename or "note.webm", cfg)
    except RuntimeError as exc:
        return 200, {"error": str(exc)}

    if not text:
        return 200, {"error": "nothing was said"}
    result = api.add_capture(cfg, text, source="voice")
    return 200, {"text": text, "path": result["path"]}


def share(cfg: Settings, fields: dict[str, str]) -> tuple[int, object]:
    """PWA share target: a phone sends title/text/url as multipart fields."""
    text = fields.get("text", "").strip()
    url = fields.get("url", "").strip()
    title = fields.get("title", "").strip()

    if not url and text.startswith(("http://", "https://")):
        url, text = text.split()[0], ""
    try:
        if url:
            result = api.capture_url(cfg, url)
        elif text:
            result = api.add_capture(
                cfg, text, source="share", title=title or None
            )
        else:
            return 400, {"error": "nothing to capture"}
    except RuntimeError as exc:
        return 200, {"error": str(exc)}
    return 200, {"path": result["path"], "duplicate": result.get("duplicate", False)}
