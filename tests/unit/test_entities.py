import unittest

from engram.core import entities


class EntityExtractionTest(unittest.TestCase):
    def test_a_leading_article_is_stripped(self):
        self.assertEqual(
            entities.extract("The Banana Protocol rotates keys."), ["banana protocol"]
        )

    def test_single_capitalised_words_are_ignored(self):
        self.assertEqual(entities.extract("We deployed Kubernetes yesterday."), [])

    def test_tags_are_entities(self):
        self.assertEqual(entities.extract("Nothing here.", ("ops", "infra")), ["infra", "ops"])

    def test_multi_word_names_are_found_mid_sentence(self):
        self.assertEqual(
            entities.extract("We migrated to Atlas Search last week."),
            ["atlas search"],
        )

    def test_aliases_present_in_the_text_become_entities(self):
        found = entities.extract("The k8s cluster is fine.", (), {"k8s": ("kubernetes",)})
        self.assertIn("k8s", found)

    def test_results_are_sorted_and_deduplicated(self):
        found = entities.extract("Banana Protocol. Banana Protocol again. Ops.")
        self.assertEqual(found, ["banana protocol"])


if __name__ == "__main__":
    unittest.main()
