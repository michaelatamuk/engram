import tempfile
import unittest
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from engram import api, config


class EmailScheduleTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.cfg = replace(
            config.load(home=root),
            vault=root / "vault",
            db_path=root / "data" / "index.db",
            email_poll_minutes=15,
        )
        self.cfg.vault.mkdir(parents=True)

    def tearDown(self):
        self._tmp.cleanup()

    def test_zero_minutes_disables_automatic_pulls(self):
        cfg = replace(self.cfg, email_poll_minutes=0)
        self.assertFalse(api.email_due(cfg))

    def test_due_after_the_interval(self):
        self.assertTrue(api.email_due(self.cfg))
        api.mark_email_pull(self.cfg, "temporary failure")

        self.assertFalse(api.email_due(self.cfg))
        self.assertTrue(
            api.email_due(self.cfg, now=datetime.now(UTC) + timedelta(minutes=16))
        )

    def test_status_reports_the_last_attempt(self):
        api.mark_email_pull(self.cfg, "bad password")
        status = api.email_status(self.cfg)

        self.assertEqual(status["auto_minutes"], 15)
        self.assertTrue(status["last_pull"])
        self.assertEqual(status["last_error"], "bad password")


if __name__ == "__main__":
    unittest.main()
