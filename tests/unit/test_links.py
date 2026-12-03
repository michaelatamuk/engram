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


if __name__ == "__main__":
    unittest.main()
