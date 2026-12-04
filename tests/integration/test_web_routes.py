"""Every JSON route through the real FastAPI app, not only the facade.

The facade tests in ``test_web_api`` cover a subset. These tests exercise the
request models, query parsing, status codes and the Pydantic response models of
the routers so the HTTP layer itself stays covered.
"""

import base64
import io
import tempfile
import unittest
import zipfile
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from engram import api, config
from engram.interfaces.web.asgi import create_app
from engram.store import sqlite

TOKEN = "secret"


def _auth() -> dict[str, str]:
    credentials = base64.b64encode(f"engram:{TOKEN}".encode()).decode()
    return {"Authorization": f"Basic {credentials}"}


class WebRoutesTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        vault = root / "vault"
        (vault / "notes").mkdir(parents=True)
        (vault / "reading").mkdir()
        (vault / "notes" / "alpha.md").write_text(
            "---\ntags: [alpha]\n---\n# Alpha\n\nAlpha links to [[notes/beta]].\n",
            encoding="utf-8",
        )
        (vault / "notes" / "beta.md").write_text(
            "---\ntags: [beta]\n---\n# Beta\n\nBeta follows Alpha.\n",
            encoding="utf-8",
        )
        (vault / "reading" / "slow.md").write_text(
            "---\n"
            "url: https://example.com/slow\n"
            "title: Slow\n"
            "author: Ada\n"
            "saved: 2026-12-01T09:00:00+00:00\n"
            "status: reading\n"
            "---\n"
            "Do fewer things.\n",
            encoding="utf-8",
        )

        self.cfg = replace(
            config.load(home=root),
            vault=vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=64,
            rewrite="off",
            aliases=root / "missing.toml",
            token=TOKEN,
            llm_base_url="http://127.0.0.1:9/v1",
        )
        conn = sqlite.connect(self.cfg.db_path)
        api.ingest(conn, self.cfg)
        conn.close()
        self.highlight = api.add_highlight(
            self.cfg,
            "reading/slow.md",
            "Do fewer things.",
            "One line.",
            0,
            16,
        )

        ui = root / "ui"
        ui.mkdir()
        (ui / "index.html").write_text("<html>engram</html>", encoding="utf-8")
        self.client = TestClient(
            create_app(self.cfg, static_dir=ui), base_url="http://127.0.0.1"
        )

    def tearDown(self):
        self.client.close()
        self._tmp.cleanup()

    def _get(self, path: str):
        response = self.client.get(path, headers=_auth())
        return response.status_code, response.json() if response.content else None

    def _post(self, path: str, payload: dict):
        response = self.client.post(path, json=payload, headers=_auth())
        return response.status_code, response.json() if response.content else None

    def test_remember_and_recall_a_personal_fact(self):
        status, remembered = self._post(
            "/api/memory/remember",
            {
                "text": "My birthday is July 30.",
                "key": "birthday",
                "remind": "07-30",
                "expires": "2099-01-01",
                "scope": "project:engram",
            },
        )
        self.assertEqual(status, 200, remembered)
        self.assertEqual(remembered["key"], "birthday")

        status, recalled = self._get("/api/memory/recall?q=birthday")

        self.assertEqual(status, 200, recalled)
        self.assertEqual(recalled["items"][0]["key"], "birthday")
        self.assertIn("July 30", recalled["items"][0]["text"])
        self.assertGreater(recalled["items"][0]["strength"], 0.99)

        status, confirmed = self._post(
            "/api/memory/confirm", {"key": "birthday"}
        )
        self.assertEqual(status, 200, confirmed)
        self.assertEqual(confirmed["confirmations"], 2)

        status, stale = self._get("/api/memory/stale")
        self.assertEqual(status, 200, stale)
        self.assertEqual(stale["items"], [])
        self.assertEqual(recalled["items"][0]["scope"], "project:engram")

        status, scoped = self._get(
            "/api/memory/recall?scope=project%3Aengram"
        )
        self.assertEqual(status, 200, scoped)
        self.assertEqual(len(scoped["items"]), 1)

        status, why = self._get("/api/memory/why?key=birthday")
        self.assertEqual(status, 200, why)
        self.assertTrue(why["revisions"])
        self.assertEqual(why["remind"], "07-30")
        self.assertEqual(why["expires"], "2099-01-01")

        status, forgotten = self._post(
            "/api/memory/forget",
            {"key": "birthday", "reason": "wrong date"},
        )
        self.assertEqual(status, 200, forgotten)
        self.assertIn("birthday", forgotten["trashed"])

        status, why_forgotten = self._get("/api/memory/why?key=birthday")
        self.assertEqual(status, 200, why_forgotten)
        self.assertTrue(why_forgotten["forgotten"])
        self.assertEqual(why_forgotten["reason"], "wrong date")

    def test_memory_export_and_import(self):
        status, _ = self._post(
            "/api/memory/remember",
            {"text": "Portable fact.", "key": "portable"},
        )
        self.assertEqual(status, 200)

        status, exported = self._get("/api/memory/export")
        self.assertEqual(status, 200, exported)
        self.assertEqual(exported["facts"][0]["key"], "portable")

        status, imported = self._post(
            "/api/memory/import", {"facts": exported["facts"]}
        )
        self.assertEqual(status, 200, imported)
        self.assertEqual(imported["imported"], 1)
        self.assertEqual(imported["failed"], 0)

    def test_memory_duplicates_can_be_merged(self):
        for key, text in (
            ("birthday", "My birthday is July 30."),
            ("birthday-copy", "My birthday is on July 30."),
        ):
            status, _ = self._post(
                "/api/memory/remember", {"text": text, "key": key}
            )
            self.assertEqual(status, 200)

        status, found = self._get("/api/memory/duplicates")
        self.assertEqual(status, 200, found)
        self.assertEqual(len(found["items"]), 1)

        keep = found["items"][0]["keep"]["key"]
        drop = found["items"][0]["drop"]["key"]
        status, merged = self._post(
            "/api/memory/merge", {"keep": keep, "drop": drop}
        )
        self.assertEqual(status, 200, merged)
        self.assertEqual(merged["dropped"], drop)

        status, found = self._get("/api/memory/duplicates")
        self.assertEqual(status, 200, found)
        self.assertEqual(found["items"], [])

    def test_calendar_feed_is_served(self):
        response = self.client.get("/api/calendar.ics", headers=_auth())

        self.assertEqual(response.status_code, 200)
        self.assertIn("text/calendar", response.headers["content-type"])
        self.assertIn("BEGIN:VCALENDAR", response.text)

    def test_agent_summary_route(self):
        status, summary = self._get("/api/agents/summary")

        self.assertEqual(status, 200, summary)
        self.assertEqual(summary["total"], 0)
        self.assertEqual(summary["by_tool"], [])

    def test_weekly_review_route(self):
        status, review = self._post("/api/weekly", {})
        self.assertEqual(status, 200, review)
        self.assertTrue(review["path"].startswith("reviews/"))
        self.assertTrue((self.cfg.vault / review["path"]).is_file())

    def test_git_status_route(self):
        status, payload = self._get("/api/git")
        self.assertEqual(status, 200, payload)
        self.assertFalse(payload["enabled"])

        status, error = self._post("/api/git/commit", {})
        self.assertEqual(status, 400, error)
        self.assertIn("git repository", error["error"])

    def test_encrypted_backup_route(self):
        response = self.client.post(
            "/api/backup/encrypted",
            json={"password": "secret"},
            headers=_auth(),
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.content.startswith(b"ENGRAM-ENC-1\n"))
        self.assertIn(".enc", response.headers["content-disposition"])

    def test_export_site_zip(self):
        response = self.client.get("/api/export/site", headers=_auth())

        self.assertEqual(response.status_code, 200)
        self.assertTrue(zipfile.is_zipfile(io.BytesIO(response.content)))
        self.assertIn("attachment", response.headers["content-disposition"])

    def test_calendar_feed_token_grants_anonymous_read(self):
        response = self.client.get("/api/calendar.ics")
        self.assertEqual(response.status_code, 401)

        status, feed = self._post("/api/calendar/feed", {})
        self.assertEqual(status, 200, feed)
        token = feed["token"]
        self.assertTrue(token)

        response = self.client.get(f"/api/calendar.ics?token={token}")
        self.assertEqual(response.status_code, 200)
        self.assertIn("BEGIN:VCALENDAR", response.text)

        response = self.client.get("/api/calendar.ics?token=wrong")
        self.assertEqual(response.status_code, 401)

        status, revoked = self._post("/api/calendar/feed/revoke", {})
        self.assertEqual(status, 200, revoked)
        self.assertFalse(revoked["enabled"])

        response = self.client.get(f"/api/calendar.ics?token={token}")
        self.assertEqual(response.status_code, 401)

    def test_public_share_link(self):
        status, share = self._post(
            "/api/shares", {"path": "notes/alpha.md"}
        )
        self.assertEqual(status, 200, share)

        page = self.client.get(f"/s/{share['token']}")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Alpha", page.text)
        self.assertIn("noindex", page.headers["x-robots-tag"])
        self.assertIn("sandbox", page.headers["content-security-policy"])

        self.assertEqual(self.client.get("/s/wrong").status_code, 404)

        status, revoked = self._post(
            "/api/shares/revoke", {"id": share["id"]}
        )
        self.assertEqual(status, 200, revoked)
        self.assertTrue(revoked["revoked"])
        self.assertEqual(
            self.client.get(f"/s/{share['token']}").status_code, 404
        )

        status, listed = self._get("/api/shares")
        self.assertEqual(status, 200, listed)
        self.assertEqual(listed["items"], [])

    def test_email_pull_route(self):
        status, state = self._get("/api/email/status")
        self.assertEqual(status, 200, state)
        self.assertEqual(state["auto_minutes"], 0)

        with patch(
            "engram.api.pull_email",
            return_value={"checked": 3, "imported": 2, "skipped": 1},
        ):
            status, result = self._post("/api/email/pull", {})
        self.assertEqual(status, 200, result)
        self.assertEqual(result["imported"], 2)
        self.assertEqual(result["skipped"], 1)

    def test_complete_task_route(self):
        note = self.cfg.vault / "notes" / "tasks.md"
        note.write_text(
            "- [ ] ship it @due(2026-12-05)\n"
            "- [ ] water @due(2026-12-05) @repeat(week)\n",
            encoding="utf-8",
        )

        status, done = self._post(
            "/api/tasks/complete",
            {"path": "notes/tasks.md", "task": "ship it"},
        )
        self.assertEqual(status, 200, done)
        self.assertTrue(done["completed"])
        self.assertIn("- [x] ship it", note.read_text(encoding="utf-8"))

        status, repeated = self._post(
            "/api/tasks/complete",
            {"path": "notes/tasks.md", "task": "water"},
        )
        self.assertEqual(status, 200, repeated)
        self.assertFalse(repeated["completed"])
        self.assertEqual(repeated["repeat"], "week")
        self.assertIn("@repeat(week)", note.read_text(encoding="utf-8"))

        status, missing = self._post(
            "/api/tasks/complete",
            {"path": "notes/tasks.md", "task": "missing"},
        )
        self.assertEqual(status, 404)

    def test_agent_tokens_round_trip(self):
        status, created = self._post(
            "/api/agents/tokens",
            {
                "name": "e2e-agent",
                "scopes": "read",
                "fact_scopes": "user,project:engram",
            },
        )
        self.assertEqual(status, 200, created)
        self.assertTrue(created["token"].startswith("engram_"))
        self.assertEqual(
            created["fact_scopes"], ["project:engram", "user"]
        )

        status, listed = self._get("/api/agents/tokens")
        self.assertEqual(status, 200, listed)
        self.assertEqual(listed["items"][0]["name"], "e2e-agent")
        self.assertEqual(
            listed["items"][0]["fact_scopes"], ["project:engram", "user"]
        )
        self.assertEqual(listed["items"][0]["calls_today"], 0)
        self.assertNotIn("token", listed["items"][0])

        status, revoked = self._post(
            "/api/agents/tokens/revoke", {"name": "e2e-agent"}
        )
        self.assertEqual(status, 200, revoked)
        self.assertTrue(self._get("/api/agents/tokens")[1]["items"][0]["revoked"])

    def test_agent_activity_lists_mcp_tool_calls(self):
        conn = sqlite.connect(self.cfg.db_path)
        api._record_event(
            conn,
            "mcp.tool",
            "platform_contract",
            {
                "transport": "http",
                "agent": "laptop-agent",
                "ok": True,
                "duration_ms": 1.5,
                "error": "",
            },
        )
        conn.commit()
        conn.close()

        status, payload = self._get("/api/agents/activity")

        self.assertEqual(status, 200, payload)
        self.assertEqual(payload["items"][0]["tool"], "platform_contract")
        self.assertEqual(payload["items"][0]["agent"], "laptop-agent")
        self.assertTrue(payload["items"][0]["ok"])

    def test_search_can_explain_the_match(self):
        status, payload = self._get("/api/search?q=Alpha&explain=1")
        self.assertEqual(status, 200, payload)
        self.assertTrue(payload["items"])
        item = payload["items"][0]
        self.assertIn("vector_rank", item)
        self.assertIn("fts_rank", item)

    def test_history_and_revision_restore(self):
        status, payload = self._get("/api/notes/history?path=notes/alpha.md")
        self.assertEqual(status, 200, payload)
        self.assertTrue(payload["items"])
        sha = payload["items"][0]["sha"]
        status, restored = self._post(
            "/api/notes/restore", {"path": "notes/alpha.md", "sha": sha}
        )
        self.assertEqual(status, 200, restored)
        self.assertEqual(restored["path"], "notes/alpha.md")

    def test_trash_round_trip(self):
        status, payload = self._get("/api/trash")
        self.assertEqual(status, 200, payload)
        self.assertEqual(payload["items"], [])

        status, deleted = self._post(
            "/api/notes/delete", {"path": "notes/beta.md"}
        )
        self.assertEqual(status, 200, deleted)

        status, payload = self._get("/api/trash")
        self.assertEqual(status, 200, payload)
        self.assertEqual(len(payload["items"]), 1)
        self.assertEqual(payload["items"][0]["path"], "notes/beta.md")

        status, restored = self._post(
            "/api/trash/restore", {"name": deleted["trashed"]}
        )
        self.assertEqual(status, 200, restored)
        self.assertEqual(restored["path"], "notes/beta.md")

        status, payload = self._get("/api/note?path=notes/beta.md")
        self.assertEqual(status, 200, payload)

    def test_saved_searches_and_research_round_trip(self):
        status, payload = self._get("/api/saved")
        self.assertEqual(status, 200, payload)
        self.assertEqual(payload["items"], [])

        status, created = self._post(
            "/api/saved",
            {"name": "alpha", "query": "tag:alpha", "frequency": "off"},
        )
        self.assertEqual(status, 200, created)
        self.assertEqual(created["name"], "alpha")

        status, payload = self._get("/api/saved")
        self.assertEqual(status, 200, payload)
        self.assertEqual(len(payload["items"]), 1)

        status, result = self._post(
            "/api/research", {"name": "alpha", "force": True}
        )
        self.assertEqual(status, 200, result)
        self.assertIn("written", result)

        status, removed = self._post(
            "/api/saved/remove", {"name": "alpha"}
        )
        self.assertEqual(status, 200, removed)
        self.assertEqual(removed["removed"], 1)

    def test_proposals_generate_and_reject(self):
        (self.cfg.vault / "dup-a.md").write_text(
            "# A\n\nThe same body.", encoding="utf-8"
        )
        (self.cfg.vault / "dup-b.md").write_text(
            "# B\n\nThe same body.", encoding="utf-8"
        )
        conn = sqlite.connect(self.cfg.db_path)
        try:
            api.ingest(conn, self.cfg)
        finally:
            conn.close()

        status, result = self._post("/api/proposals/generate", {})
        self.assertEqual(status, 200, result)
        self.assertGreaterEqual(result["merges"], 1)

        status, payload = self._get("/api/proposals")
        self.assertEqual(status, 200, payload)
        self.assertTrue(payload["items"])
        proposal = payload["items"][0]

        status, rejected = self._post(
            "/api/proposals/reject", {"id": proposal["id"]}
        )
        self.assertEqual(status, 200, rejected)
        self.assertEqual(rejected["rejected"], proposal["id"])

    def test_memory_routes(self):
        status, payload = self._get("/api/entities")
        self.assertEqual(status, 200, payload)
        self.assertIn("items", payload)

        status, payload = self._get("/api/memory?entity=missing")
        self.assertEqual(status, 404)

        status, payload = self._post("/api/entities/rebuild", {})
        self.assertEqual(status, 200, payload)
        self.assertIn("entities", payload)
        self.assertIn("mentions", payload)

    def test_import_and_restore_validation(self):
        response = self.client.post(
            "/api/import",
            data={"kind": "unknown"},
            files={"file": ("x.txt", b"x")},
            headers=_auth(),
        )
        self.assertEqual(response.status_code, 400)

        response = self.client.post(
            "/api/restore",
            data={"confirm": "true"},
            files={"file": ("x.zip", b"not a zip")},
            headers=_auth(),
        )
        self.assertEqual(response.status_code, 409)

    def test_folder_import(self):
        response = self.client.post(
            "/api/import/tree",
            data={"target": "imported/test"},
            files=[
                ("files", ("notes/a.md", b"# A\n\nbody", "text/markdown")),
                ("files", ("notes/b.md", b"# B\n\nbody", "text/markdown")),
            ],
            headers=_auth(),
        )
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["kind"], "folder")
        self.assertGreaterEqual(payload["result"]["imported"], 2)
        self.assertTrue(
            (self.cfg.vault / "imported/test/notes/a.md").is_file()
        )

    def test_daily_note_and_templates(self):
        status, payload = self._get("/api/templates")
        self.assertEqual(status, 200, payload)
        self.assertIn("daily", payload["items"])

        status, payload = self._get("/api/templates/content?name=daily")
        self.assertEqual(status, 200, payload)
        self.assertIn("{{date}}", payload["content"])

        status, payload = self._post("/api/daily", {"date": "2026-12-03"})
        self.assertEqual(status, 200, payload)
        self.assertTrue(payload["created"])
        self.assertEqual(payload["path"], "daily/2026-12-03.md")

        status, payload = self._get("/api/note?path=daily/2026-12-03.md")
        self.assertEqual(status, 200, payload)
        self.assertIn("2026-12-03", payload["raw"])

    def test_read_routes_return_typed_payloads(self):
        for path in (
            "/api/stats",
            "/api/digest",
            "/api/tags",
            "/api/hygiene",
            "/api/timeline",
            "/api/graph",
            "/api/health",
            "/api/usage?days=7",
            "/api/notes/list",
            "/api/schema",
            "/api/reading",
            "/api/highlights",
            "/api/reviews/due",
            "/api/settings",
            "/api/settings/impact?keys=appearance.theme",
            "/api/settings/export",
            "/api/export/digest",
        ):
            with self.subTest(path=path):
                status, payload = self._get(path)
                self.assertEqual(status, 200, payload)
                self.assertIsInstance(payload, dict)

        status, payload = self._get("/api/note?path=notes/alpha.md")
        self.assertEqual(status, 200)
        self.assertIn("Alpha", payload["text"])

        status, payload = self._get("/api/links?path=notes/alpha.md")
        self.assertEqual(status, 200)
        self.assertTrue(payload["outgoing"])

        status, payload = self._get("/api/properties?path=notes/alpha.md")
        self.assertEqual(status, 200)
        self.assertIn("values", payload)

        status, payload = self._get("/api/neighbourhood?path=notes/alpha.md")
        self.assertEqual(status, 200)
        self.assertIn("center", payload)

        status, payload = self._get("/api/export/note?path=notes/alpha.md")
        self.assertEqual(status, 200)
        self.assertIn("Alpha", payload["text"])

        status, payload = self._get("/api/export/note?path=notes/alpha.md&format=html")
        self.assertEqual(status, 200)
        self.assertTrue(payload["media"])

    def test_note_crud_bulk_and_undo(self):
        status, created = self._post(
            "/api/notes",
            {"path": "notes/gamma.md", "content": "# Gamma\n\nGamma body.\n"},
        )
        self.assertEqual(status, 200, created)
        self.assertEqual(created["path"], "notes/gamma.md")

        status, tags = self._post(
            "/api/notes/tags", {"path": "notes/gamma.md", "tags": ["new", "alpha"]}
        )
        self.assertEqual(status, 200)
        self.assertIn("sha", tags)

        status, prop = self._post(
            "/api/notes/property",
            {"path": "notes/gamma.md", "name": "rating", "value": "5"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(prop["value"], "5")

        status, renamed = self._post(
            "/api/notes/rename", {"from": "notes/gamma.md", "to": "notes/delta.md"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(renamed["path"], "notes/delta.md")

        status, bulk = self._post(
            "/api/notes/bulk",
            {"action": "tag", "paths": ["notes/delta.md"], "value": "bulk"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(bulk["changed"], 1)

        status, undone = self._post("/api/notes/undo", {"undo": bulk["undo"]})
        self.assertEqual(status, 200)
        self.assertEqual(undone["restored"], 1)

        status, deleted = self._post("/api/notes/delete", {"path": "notes/delta.md"})
        self.assertEqual(status, 200)
        self.assertTrue(deleted["trashed"])

    def test_property_schema_round_trip(self):
        status, saved = self._post(
            "/api/schema",
            {
                "properties": [
                    {"name": "rating", "type": "number", "scope": "notes"},
                    {"name": "owner", "type": "text", "scope": ""},
                ]
            },
        )
        self.assertEqual(status, 200, saved)
        self.assertEqual([item["name"] for item in saved["properties"]], ["rating", "owner"])

        status, loaded = self._get("/api/schema")
        self.assertEqual(status, 200)
        self.assertEqual({item["type"] for item in loaded["properties"]}, {"number", "text"})

    def test_highlights_and_reviews(self):
        status, created = self._post(
            "/api/highlights",
            {
                "path": "reading/slow.md",
                "quote": "Do fewer things.",
                "comment": "again",
                "start": 0,
                "end": 16,
            },
        )
        self.assertEqual(status, 200, created)

        status, listed = self._get("/api/highlights?path=reading/slow.md")
        self.assertEqual(status, 200)
        self.assertEqual(len(listed["items"]), 2)

        status, all_highlights = self._get("/api/highlights")
        self.assertEqual(status, 200)
        self.assertEqual(len(all_highlights["items"]), 2)

        status, review = self._post("/api/reviews", {"highlight_id": created["id"]})
        self.assertEqual(status, 200)
        self.assertEqual(review["highlight_id"], created["id"])
        self.assertNotIn("annotation_id", review)

        conn = sqlite.connect(self.cfg.db_path)
        conn.execute(
            "UPDATE reviews SET due = ?",
            (datetime.now(UTC).isoformat(timespec="seconds"),),
        )
        conn.commit()
        conn.close()

        status, due = self._get("/api/reviews/due")
        self.assertEqual(status, 200)
        self.assertTrue(due["items"])
        card = due["items"][0]
        self.assertEqual(card["highlight_id"], created["id"])
        self.assertNotIn("annotation_id", card)

        status, answered = self._post(
            "/api/reviews/answer", {"id": card["id"], "result": "remembered"}
        )
        self.assertEqual(status, 200, answered)
        self.assertIn("due", answered)

        status, exported = self._get(f"/api/highlights/export?id={created['id']}")
        self.assertEqual(status, 200)
        self.assertIn("Do fewer things.", exported["text"])

        status, note = self._post("/api/highlights/note", {"id": created["id"]})
        self.assertEqual(status, 200)
        self.assertTrue(note["path"])

        status, removed = self._post("/api/highlights/delete", {"id": created["id"]})
        self.assertEqual(status, 200)
        self.assertGreaterEqual(removed["deleted"], 1)

    def test_deprecated_annotation_routes_are_gone(self):
        status, _ = self._get("/api/annotations")
        self.assertEqual(status, 404)

        status, _ = self._post(
            "/api/annotations",
            {
                "path": "reading/slow.md",
                "quote": "Do fewer things.",
                "comment": "legacy client",
                "start": 0,
                "end": 16,
            },
        )
        self.assertEqual(status, 404)

        status, _ = self._post(
            "/api/annotations/delete", {"id": self.highlight["id"]}
        )
        self.assertEqual(status, 404)

    def test_reading_status_and_save(self):
        status, changed = self._post(
            "/api/reading/status", {"path": "reading/slow.md", "status": "done"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(changed["value"], "done")

        with patch(
            "engram.interfaces.web.routers.reading.items.api.save_reading",
            return_value={"path": "reading/new.md", "duplicate": False},
        ):
            status, saved = self._post(
                "/api/reading", {"url": "https://example.com/new", "author": "Ada"}
            )
        self.assertEqual(status, 200)
        self.assertEqual(saved["path"], "reading/new.md")

    def test_capture_and_model_backed_ops(self):
        with patch(
            "engram.interfaces.web.routers.notes.capture.api.capture_url",
            return_value={"path": "inbox/captured.md", "duplicate": False},
        ):
            status, captured = self._post(
                "/api/capture/url",
                {"url": "https://example.com/page", "tags": ["Read", ""]},
            )
        self.assertEqual(status, 200)
        self.assertEqual(captured["path"], "inbox/captured.md")

        status, feedback = self._post(
            "/api/feedback", {"q": "alpha", "useful": True, "sources": []}
        )
        self.assertEqual(status, 200)
        self.assertTrue(feedback["ok"])

        with patch(
            "engram.interfaces.web.routers.backups.api.verify_answer",
            return_value={"unsupported": ["claim"]},
        ):
            status, verified = self._post(
                "/api/verify", {"q": "alpha", "answer": "Alpha exists."}
            )
        self.assertEqual(status, 200)
        self.assertEqual(verified["unsupported"], ["claim"])

        with patch(
            "engram.interfaces.web.routers.backups.api.extract_table",
            return_value={
                "columns": ["name"],
                "rows": [
                    {"path": "notes/alpha.md", "values": {"name": "Alpha"}}
                ],
            },
        ):
            status, extracted = self._post(
                "/api/extract", {"paths": ["notes/alpha.md"], "columns": ["name"]}
            )
        self.assertEqual(status, 200)
        self.assertEqual(extracted["rows"][0]["values"]["name"], "Alpha")

    def test_settings_update_reset_import_and_test(self):
        status, updated = self._post(
            "/api/settings", {"values": {"appearance.theme": "dark"}}
        )
        self.assertEqual(status, 200, updated)
        self.assertIn("appearance.theme", updated["changes"])

        status, exported = self._get("/api/settings/export")
        self.assertEqual(status, 200)
        self.assertTrue(exported["text"])

        status, imported = self._post(
            "/api/settings/import", {"text": exported["text"]}
        )
        self.assertEqual(status, 200, imported)

        status, reset = self._post(
            "/api/settings/reset", {"key": "appearance.theme"}
        )
        self.assertEqual(status, 200)
        self.assertTrue(reset["removed"])

        with patch(
            "engram.interfaces.web.routers.settings.probe.api.test_connection",
            return_value={"ok": True, "message": "reachable"},
        ):
            status, tested = self._post(
                "/api/settings/test", {"service": "answers"}
            )
        self.assertEqual(status, 200)
        self.assertTrue(tested["ok"])

        status, reset_all = self._post(
            "/api/settings/reset-all", {"confirm": True}
        )
        self.assertEqual(status, 200)
        self.assertTrue(reset_all["reset"])


if __name__ == "__main__":
    unittest.main()
