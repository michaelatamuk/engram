import unittest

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


if __name__ == "__main__":
    unittest.main()
