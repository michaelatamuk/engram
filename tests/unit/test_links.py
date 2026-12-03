import unittest

from engram.core import links


class LinkParseTest(unittest.TestCase):
    def test_plain_link(self):
        parsed = links.parse("See [[Kafka]].")
        self.assertEqual([link.target for link in parsed], ["Kafka"])

    def test_anchor_and_alias(self):
        parsed = links.parse("See [[Kafka#Rollback|the rollback section]].")
        self.assertEqual(parsed[0].target, "Kafka")
        self.assertEqual(parsed[0].anchor, "Rollback")
        self.assertEqual(parsed[0].alias, "the rollback section")

    def test_duplicates_are_collapsed(self):
        parsed = links.parse("[[A]] and [[A]] and [[a]]")
        self.assertEqual(len(parsed), 1)

    def test_embeds_are_ignored(self):
        self.assertEqual(links.parse("![[image.png]]"), [])

    def test_normalise_strips_the_extension_and_case(self):
        self.assertEqual(links.normalise("Notes/Kafka.MD"), "notes/kafka")

    def test_normalise_handles_backslashes(self):
        self.assertEqual(links.normalise("notes\\kafka"), "notes/kafka")

    def test_rewrite_preserves_anchors_aliases_and_embeds(self):
        text = "[[Kafka]] [[Kafka#Rollback|the rollback]] ![[Kafka]] [[Other]]"
        updated, count = links.rewrite_targets(
            text, {"kafka", "notes/kafka"}, "notes/streaming"
        )

        self.assertEqual(count, 3)
        self.assertIn("[[notes/streaming]]", updated)
        self.assertIn("[[notes/streaming#Rollback|the rollback]]", updated)
        self.assertIn("![[notes/streaming]]", updated)
        self.assertIn("[[Other]]", updated)


if __name__ == "__main__":
    unittest.main()
