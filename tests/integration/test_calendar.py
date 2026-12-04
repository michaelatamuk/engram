import tempfile
import unittest
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from engram import api, config
from engram.store import sqlite

NOW = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)


class CalendarTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        vault = root / "vault"
        (vault / "notes").mkdir(parents=True)
        (vault / "memory").mkdir()
        (vault / "inbox" / "meetings").mkdir(parents=True)
        (vault / "inbox" / "meetings" / "review.md").write_text(
            "---\n"
            "type: meeting\n"
            "summary: Design review\n"
            "start: 2026-12-08T09:00:00Z\n"
            "end: 2026-12-08T10:00:00Z\n"
            "location: Room 4\n"
            "rrule: FREQ=WEEKLY\n"
            "status: confirmed\n"
            "---\nBody.\n",
            encoding="utf-8",
        )
        (vault / "inbox" / "meetings" / "cancelled.md").write_text(
            "---\n"
            "type: meeting\n"
            "summary: Cancelled review\n"
            "start: 2026-12-09T09:00:00Z\n"
            "status: cancelled\n"
            "---\nBody.\n",
            encoding="utf-8",
        )
        (vault / "notes" / "plan.md").write_text(
            "# Plan\n\n- [ ] send the report, then review @due(2026-12-05)\n"
            "- [ ] water the plants @due(2026-12-06) @repeat(week)\n"
            "- [ ] no date",
            encoding="utf-8",
        )
        (vault / "memory" / "birthday.md").write_text(
            "---\ntype: memory\nremind: 12-07\n---\nMy birthday is Dec 7.",
            encoding="utf-8",
        )
        (vault / "memory" / "expired.md").write_text(
            "---\ntype: memory\nremind: 12-04\nexpires: 2026-12-02\n---\nOld.",
            encoding="utf-8",
        )
        self.cfg = replace(
            config.load(home=root),
            vault=vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=64,
            rewrite="off",
        )
        self.conn = sqlite.connect(self.cfg.db_path)
        api.ingest(self.conn, self.cfg)

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_calendar_has_due_tasks_and_live_reminders(self):
        text = api.calendar_ics(self.conn, self.cfg, now=NOW)

        self.assertIn("BEGIN:VCALENDAR", text)
        self.assertIn("DTSTART;VALUE=DATE:20261205", text)
        self.assertIn("SUMMARY:send the report\\, then review", text)
        self.assertIn("DTSTART;VALUE=DATE:20261207", text)
        self.assertIn("SUMMARY:My birthday is Dec 7.", text)
        self.assertNotIn("Old.", text)
        self.assertNotIn("no date", text)
        self.assertIn("DTSTART;VALUE=DATE:20261206", text)
        self.assertIn("RRULE:FREQ=WEEKLY", text)
        self.assertIn("DTSTART:20261208T090000Z", text)
        self.assertIn("DTEND:20261208T100000Z", text)
        self.assertIn("LOCATION:Room 4", text)
        self.assertIn("SUMMARY:Design review", text)
        self.assertIn("TRIGGER:-PT10M", text)
        self.assertIn("ACTION:DISPLAY", text)
        self.assertNotIn("Cancelled review", text)
        self.assertIn("PRODID:-//engram//calendar//EN", text)

    def test_meeting_reminder_can_be_disabled(self):
        cfg = replace(self.cfg, meeting_reminder_minutes=0)
        text = api.calendar_ics(self.conn, cfg, now=NOW)
        self.assertNotIn("BEGIN:VALARM", text)


if __name__ == "__main__":
    unittest.main()
