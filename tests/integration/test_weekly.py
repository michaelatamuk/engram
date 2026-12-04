import tempfile
import unittest
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from engram import api, config
from engram.store import sqlite


class WeeklyReviewTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.cfg = replace(
            config.load(home=root),
            vault=root / "vault",
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=32,
            rewrite="off",
            aliases=root / "missing.toml",
        )
        (self.cfg.vault / "notes").mkdir(parents=True)
        (self.cfg.vault / "notes" / "plan.md").write_text(
            "# Plan\n\n- [ ] ship the report @due(2026-12-05)\n",
            encoding="utf-8",
        )
        (self.cfg.vault / "notes" / "ideas.md").write_text(
            "# Ideas\n\nA thought.", encoding="utf-8"
        )
        conn = sqlite.connect(self.cfg.db_path)
        try:
            api.ingest(conn, self.cfg)
        finally:
            conn.close()

    def tearDown(self):
        self._tmp.cleanup()

    def test_due_only_on_monday_after_the_time(self):
        monday = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)
        self.assertTrue(api.weekly_review_due(monday, "", "08:00"))
        self.assertFalse(
            api.weekly_review_due(
                datetime(2026, 12, 7, 7, 59, tzinfo=UTC), "", "08:00"
            )
        )
        self.assertFalse(
            api.weekly_review_due(
                datetime(2026, 12, 8, 9, 0, tzinfo=UTC), "", "08:00"
            )
        )
        self.assertFalse(
            api.weekly_review_due(monday, "2026-W50", "08:00")
        )

    def test_weekly_review_note_has_the_sections(self):
        result = api.weekly_review(self.cfg)

        iso = datetime.now(UTC).date().isocalendar()
        self.assertEqual(result["week"], f"{iso.year}-W{iso.week:02d}")
        self.assertEqual(result["path"], f"reviews/week-{result['week']}.md")
        text = (self.cfg.vault / result["path"]).read_text(encoding="utf-8")
        self.assertIn("type: weekly-review", text)
        self.assertIn("## Notes this week", text)
        self.assertIn("[[notes/plan.md]]", text)
        self.assertIn("## Open tasks", text)
        self.assertIn("- [ ] ship the report @due(2026-12-05)", text)
        self.assertIn("## Vault health", text)
        self.assertIn("files:", text)

    def test_second_call_updates_the_same_note(self):
        first = api.weekly_review(self.cfg)
        second = api.weekly_review(self.cfg)

        self.assertEqual(first["path"], second["path"])
        files = list((self.cfg.vault / "reviews").glob("*.md"))
        self.assertEqual(len(files), 1)


if __name__ == "__main__":
    unittest.main()
