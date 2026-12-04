import tempfile
import unittest
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from engram import api, config
from engram.store import sqlite

NOW = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)


class ResurfacingTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        vault = root / "vault"
        (vault / "notes").mkdir(parents=True)

        (vault / "notes" / "atlas.md").write_text(
            "---\nproject: atlas\ncreated: 2025-12-03\n---\n"
            "# Atlas Search\n\nAtlas Search replaced the old index.\n\n"
            "- [ ] document the migration @due(2026-12-05) @repeat(week)\n"
            "- [x] ship it",
            encoding="utf-8",
        )
        (vault / "notes" / "atlas-plan.md").write_text(
            "---\nproject: atlas\n---\n"
            "# Atlas Rollout\n\nAtlas Search rollout runs in three waves.",
            encoding="utf-8",
        )
        (vault / "notes" / "bread.md").write_text(
            "# Sourdough\n\nFeed the starter every day.", encoding="utf-8"
        )
        (vault / "inbox" / "meetings").mkdir(parents=True)
        (vault / "inbox" / "meetings" / "review.md").write_text(
            "---\n"
            "type: meeting\n"
            "summary: Design review\n"
            "start: 2026-12-05T09:00:00Z\n"
            "location: Room 4\n"
            "status: confirmed\n"
            "---\nBody.\n",
            encoding="utf-8",
        )
        (vault / "inbox" / "meetings" / "cancelled.md").write_text(
            "---\n"
            "type: meeting\n"
            "summary: Cancelled review\n"
            "start: 2026-12-04T09:00:00Z\n"
            "status: cancelled\n"
            "---\nBody.\n",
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
            memory=True,
        )
        self.conn = sqlite.connect(self.cfg.db_path)
        api.ingest(self.conn, self.cfg)

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_related_notes_share_an_entity(self):
        rows = api.related(self.conn, self.cfg, "notes/atlas.md", k=2)

        self.assertTrue(rows)
        self.assertEqual(rows[0]["path"], "notes/atlas-plan.md")
        self.assertIn("atlas search", rows[0]["reason"])

    def test_searches_are_logged_and_zero_results_surface(self):
        api.search(self.conn, self.cfg, "zanzibar quokka")
        api.search(self.conn, self.cfg, "Atlas Search")

        data = api.digest(self.conn, self.cfg, now=NOW)

        texts = [row["text"] for row in data["zero_results"]]
        self.assertIn("zanzibar quokka", texts)
        self.assertNotIn("Atlas Search", texts)

    def test_digest_shows_annual_memory_reminders(self):
        (self.cfg.vault / "memory").mkdir()
        (self.cfg.vault / "memory" / "birthday.md").write_text(
            "---\ntype: memory\nremind: 12-05\n---\nMy birthday is Dec 5.",
            encoding="utf-8",
        )
        (self.cfg.vault / "memory" / "expired.md").write_text(
            "---\ntype: memory\nremind: 12-04\nexpires: 2026-12-02\n---\nOld.",
            encoding="utf-8",
        )
        api.ingest(self.conn, self.cfg)

        data = api.digest(self.conn, self.cfg, now=NOW)

        reminder = next(
            item for item in data["reminders"] if item["path"] == "memory/birthday.md"
        )
        self.assertEqual(reminder["days"], 2)
        self.assertEqual(reminder["date"], "2026-12-05")
        self.assertNotIn(
            "memory/expired.md",
            [item["path"] for item in data["reminders"]],
        )

    def test_digest_collects_tasks_projects_and_the_day(self):
        data = api.digest(self.conn, self.cfg, now=NOW)

        task = next(
            item for item in data["tasks"] if item["path"] == "notes/atlas.md"
        )
        self.assertEqual(task["task"], "document the migration")
        self.assertEqual(task["due"], "2026-12-05")
        self.assertEqual(task["repeat"], "week")
        self.assertNotIn("ship it", [item["task"] for item in data["tasks"]])
        self.assertEqual(
            [(item["summary"], item["location"]) for item in data["meetings"]],
            [("Design review", "Room 4")],
        )
        self.assertIn({"project": "atlas", "notes": 2}, data["projects"])
        self.assertTrue(
            any(item["path"] == "notes/atlas.md" for item in data["on_this_day"])
        )
        self.assertIsNotNone(data["serendipity"])

    def test_digest_writes_a_note_and_excludes_itself(self):
        first = api.digest(self.conn, self.cfg, now=NOW)
        result = api.write_digest(self.cfg, first)
        self.assertEqual(result["path"], "notes/digest/2026-12-03.md")

        second = api.digest(self.conn, self.cfg, now=NOW)

        paths = {item["path"] for item in second["tasks"]}
        self.assertNotIn("notes/digest/2026-12-03.md", paths)

    def test_saved_searches_round_trip(self):
        api.add_saved_search(self.cfg, "atlas", "Atlas Search")
        rows = api.saved_searches(self.cfg)
        self.assertEqual(rows[0]["name"], "atlas")

        data = api.digest(self.conn, self.cfg, now=NOW)
        self.assertEqual(data["saved"][0]["name"], "atlas")
        self.assertGreater(data["saved"][0]["count"], 0)

        api.remove_saved_search(self.cfg, "atlas")
        self.assertEqual(api.saved_searches(self.cfg), [])

    def test_render_digest_has_the_sections(self):
        data = api.digest(self.conn, self.cfg, now=NOW)
        text = api.render_digest(data)

        self.assertIn("# Digest 2026-12-03", text)
        self.assertIn("## Open tasks", text)
        self.assertIn("## Projects in motion", text)


if __name__ == "__main__":
    unittest.main()
