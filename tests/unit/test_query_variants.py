import unittest

from engram.core.retrieval.query import expand, variants


class ExpandTest(unittest.TestCase):
    def test_aliases_are_appended_and_the_original_kept(self):
        self.assertEqual(
            expand("deploy k8s", {"k8s": ("kubernetes",)}),
            "deploy k8s kubernetes",
        )

    def test_unknown_words_are_untouched(self):
        self.assertEqual(expand("deploy k8s", {}), "deploy k8s")

    def test_alias_lookup_ignores_case_and_punctuation(self):
        self.assertEqual(
            expand("K8s, again", {"k8s": ("kubernetes",)}),
            "K8s, again kubernetes",
        )


class VariantsTest(unittest.TestCase):
    def test_first_variant_is_the_expanded_text(self):
        result = variants("how do I deploy k8s", {"k8s": ("kubernetes",)})
        self.assertEqual(result[0], "how do I deploy k8s kubernetes")

    def test_second_variant_drops_stopwords(self):
        result = variants("how do I deploy k8s", {"k8s": ("kubernetes",)})
        self.assertIn("deploy k8s kubernetes", result)

    def test_at_most_three_and_never_empty(self):
        self.assertLessEqual(len(variants("a b c d e")), 3)
        self.assertEqual(variants("the"), ["the"])


if __name__ == "__main__":
    unittest.main()
