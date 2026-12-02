import unittest

from engram.core.search import fts_query, order, rrf_fuse


class RrfTest(unittest.TestCase):
    def test_item_found_by_both_retrievers_wins(self):
        fused = rrf_fuse([[1, 2], [2, 3]])
        self.assertEqual(order(fused, 3)[0], 2)

    def test_single_ranking_is_preserved(self):
        self.assertEqual(order(rrf_fuse([[5, 6, 7]]), 3), [5, 6, 7])

    def test_empty_rankings(self):
        self.assertEqual(rrf_fuse([[], []]), {})

    def test_limit_truncates(self):
        self.assertEqual(len(order(rrf_fuse([[1, 2, 3, 4]]), 2)), 2)


class FtsQueryTest(unittest.TestCase):
    def test_tokens_are_quoted(self):
        self.assertEqual(fts_query("hello world"), '"hello" OR "world"')

    def test_no_tokens_is_safe(self):
        self.assertEqual(fts_query("?!"), '""')

    def test_operators_are_neutralised_by_quoting(self):
        # NEAR stays a literal: inside quotes FTS5 never treats it as an operator.
        self.assertEqual(fts_query("a NEAR b"), '"a" OR "NEAR" OR "b"')


if __name__ == "__main__":
    unittest.main()
