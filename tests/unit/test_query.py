import unittest

from engram.core.retrieval.query import parse


class QueryParseTest(unittest.TestCase):
    def test_plain_text_has_no_filters(self):
        parsed = parse("backup restore")
        self.assertEqual(parsed.text, "backup restore")
        self.assertFalse(parsed.filters.any())

    def test_single_tag(self):
        parsed = parse("backup tag:ops")
        self.assertEqual(parsed.text, "backup")
        self.assertEqual(parsed.filters.tags, ("ops",))

    def test_several_tags_can_be_comma_separated(self):
        parsed = parse("tag:Ops,infra backup")
        self.assertEqual(parsed.filters.tags, ("ops", "infra"))

    def test_repeated_tags_are_deduplicated(self):
        parsed = parse("tag:ops tag:ops")
        self.assertEqual(parsed.filters.tags, ("ops",))

    def test_path_filter(self):
        parsed = parse("rollback path:projects/")
        self.assertEqual(parsed.filters.path, "projects/")

    def test_date_filters(self):
        parsed = parse("incident after:2026-01-01 before:2026-03-01")
        self.assertEqual(parsed.filters.after, "2026-01-01")
        self.assertEqual(parsed.filters.before, "2026-03-01")

    def test_unknown_key_stays_in_the_text(self):
        parsed = parse("ratio: 3")
        self.assertIn("ratio:", parsed.text)
        self.assertFalse(parsed.filters.any())

    def test_empty_value_stays_in_the_text(self):
        parsed = parse("path:")
        self.assertIn("path:", parsed.text)

    def test_filters_alone_leave_an_empty_query(self):
        parsed = parse("tag:ops")
        self.assertEqual(parsed.text, "")


if __name__ == "__main__":
    unittest.main()
