import unittest

from engram.parse import frontmatter


class FrontmatterTest(unittest.TestCase):
    def test_splits_metadata_from_body(self):
        meta, body = frontmatter.split(
            "---\ntags: [ops, infra]\ncreated: 2026-01-02\n---\n# Title\n\ntext"
        )
        self.assertEqual(str(meta["created"]), "2026-01-02")
        self.assertEqual(body, "# Title\n\ntext")

    def test_no_front_matter_is_a_no_op(self):
        meta, body = frontmatter.split("# Title\n\ntext")
        self.assertEqual(meta, {})
        self.assertEqual(body, "# Title\n\ntext")

    def test_bad_yaml_keeps_the_body(self):
        meta, body = frontmatter.split("---\n: : broken\n---\nbody")
        self.assertEqual(meta, {})
        self.assertEqual(body, "body")

    def test_tags_accept_a_list(self):
        self.assertEqual(frontmatter.tags_of({"tags": ["Ops", "infra"]}), ("ops", "infra"))

    def test_tags_accept_a_comma_string(self):
        self.assertEqual(frontmatter.tags_of({"tags": "ops, infra ,#ops"}), ("ops", "infra"))

    def test_tags_are_deduplicated_and_trimmed(self):
        self.assertEqual(frontmatter.tags_of({"tag": " a , ,b "}), ("a", "b"))

    def test_missing_tags(self):
        self.assertEqual(frontmatter.tags_of({}), ())

    def test_a_bom_does_not_break_front_matter(self):
        meta, body = frontmatter.split("\ufeff---\nproject: atlas\n---\n# Atlas")
        self.assertEqual(meta["project"], "atlas")
        self.assertEqual(body, "# Atlas")


if __name__ == "__main__":
    unittest.main()
