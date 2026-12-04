import unittest
from datetime import UTC, datetime

from engram.interfaces.web.serve import _notify_due

AFTERNOON = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


class NotifyDueTest(unittest.TestCase):
    def test_before_the_configured_time_is_not_due(self):
        self.assertFalse(_notify_due(AFTERNOON, "", "13:00"))

    def test_after_the_configured_time_is_due_once(self):
        self.assertTrue(_notify_due(AFTERNOON, "", "09:00"))
        self.assertFalse(_notify_due(AFTERNOON, "2026-12-05", "09:00"))

    def test_yesterday_does_not_block_today(self):
        self.assertTrue(_notify_due(AFTERNOON, "2026-12-04", "09:00"))


if __name__ == "__main__":
    unittest.main()
