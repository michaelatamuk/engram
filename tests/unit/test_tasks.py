import unittest
from datetime import date

from engram.core import tasks


class TaskTest(unittest.TestCase):
    def test_open_tasks_are_collected(self):
        text = "# Note\n\n- [ ] write the doc\n- [x] done thing\n- [ ] ship it"
        self.assertEqual(tasks.open_tasks(text), ["write the doc", "ship it"])

    def test_nested_and_bulleted_forms(self):
        text = "  - [ ] indented\n* [ ] starred\n+ [ ] plussed"
        self.assertEqual(tasks.open_tasks(text), ["indented", "starred", "plussed"])

    def test_all_tasks_reports_state(self):
        text = "- [x] done\n- [ ] open"
        self.assertEqual(tasks.all_tasks(text), [(True, "done"), (False, "open")])

    def test_plain_bullets_are_not_tasks(self):
        self.assertEqual(tasks.open_tasks("- buy milk"), [])

    def test_due_dates_are_parsed_and_stripped(self):
        text = "- [ ] write the doc @due(2026-12-05)\n- [ ] no date"
        self.assertEqual(
            tasks.open_tasks_with_due(text),
            [("write the doc", "2026-12-05"), ("no date", "")],
        )
        self.assertEqual(tasks.open_tasks(text), ["write the doc", "no date"])

    def test_invalid_due_dates_stay_in_the_text(self):
        text = "- [ ] write @due(2026-02-31)"
        self.assertEqual(
            tasks.open_tasks_with_due(text),
            [("write @due(2026-02-31)", "")],
        )

    def test_repeat_metadata_is_parsed(self):
        text = (
            "- [ ] water plants @repeat(week) @due(2026-12-05)\n"
            "- [ ] standup @repeat(day)"
        )
        self.assertEqual(
            tasks.open_tasks_with_meta(text),
            [("water plants", "2026-12-05", "week"), ("standup", "", "day")],
        )
        self.assertEqual(tasks.open_tasks(text), ["water plants", "standup"])

    def test_invalid_repeat_stays_in_the_text(self):
        text = "- [ ] review @repeat(fortnight)"
        self.assertEqual(tasks.open_tasks(text), ["review @repeat(fortnight)"])

    def test_next_due_advances_periods(self):
        today = date(2026, 12, 5)
        self.assertEqual(tasks.next_due("", "day", today), "2026-12-06")
        self.assertEqual(tasks.next_due("2026-12-05", "week", today), "2026-12-12")
        self.assertEqual(tasks.next_due("2026-12-31", "month", today), "2027-01-31")
        self.assertEqual(tasks.next_due("2027-01-31", "month", today), "2027-02-28")

    def test_overdue_repeat_restarts_from_today(self):
        today = date(2026, 12, 5)
        self.assertEqual(tasks.next_due("2026-11-01", "week", today), "2026-12-12")

    def test_rewrite_task_preserves_marker_and_metadata(self):
        line = "  * [ ] ship it @due(2026-12-05) @repeat(month)"
        self.assertEqual(
            tasks.rewrite_task(line, done=True),
            "  * [x] ship it",
        )
        self.assertEqual(
            tasks.rewrite_task(line, done=False, due="2027-01-05", repeat="month"),
            "  * [ ] ship it @due(2027-01-05) @repeat(month)",
        )


if __name__ == "__main__":
    unittest.main()
