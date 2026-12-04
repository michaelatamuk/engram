import tempfile
import unittest
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from engram import api, config
from engram.core import tasks as core_tasks
from engram.core.errors import EngramError

TODAY = datetime.now(UTC).date()


class TaskActionsTest(unittest.TestCase):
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
        self.note = self.cfg.vault / "notes" / "plan.md"
        self.note.write_text(
            "# Plan\n\n"
            "- [ ] ship the report @due(2026-12-05)\n"
            "- [ ] water the plants @due(2026-12-05) @repeat(week)\n"
            "- [ ] stale daily @due(2020-01-01) @repeat(day)\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self._tmp.cleanup()

    def _text(self) -> str:
        return self.note.read_text(encoding="utf-8")

    def test_completing_a_task_checks_the_box(self):
        result = api.complete_task(
            self.cfg, "notes/plan.md", "ship the report"
        )

        self.assertTrue(result["completed"])
        self.assertIn("- [x] ship the report @due(2026-12-05)", self._text())

    def test_repeating_task_advances_and_stays_open(self):
        result = api.complete_task(
            self.cfg, "notes/plan.md", "water the plants"
        )

        expected = core_tasks.next_due("2026-12-05", "week", TODAY)
        self.assertFalse(result["completed"])
        self.assertEqual(result["due"], expected)
        self.assertEqual(result["repeat"], "week")
        self.assertIn(
            f"- [ ] water the plants @due({expected}) @repeat(week)",
            self._text(),
        )

    def test_overdue_repeating_task_restarts_from_today(self):
        result = api.complete_task(
            self.cfg, "notes/plan.md", "stale daily"
        )

        expected = core_tasks.next_due("2020-01-01", "day", TODAY)
        self.assertEqual(result["due"], expected)
        self.assertIn(f"@due({expected})", self._text())

    def test_missing_task_reports_an_error(self):
        with self.assertRaises(EngramError):
            api.complete_task(self.cfg, "notes/plan.md", "missing")
        with self.assertRaises(EngramError):
            api.complete_task(self.cfg, "notes/missing.md", "missing")


if __name__ == "__main__":
    unittest.main()
