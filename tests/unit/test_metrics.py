import math
import unittest

from engram.core import metrics


class MetricsTest(unittest.TestCase):
    def test_recall_respects_k(self):
        self.assertEqual(metrics.recall_at_k(["a", "b"], "b", 2), 1.0)
        self.assertEqual(metrics.recall_at_k(["a", "b"], "b", 1), 0.0)

    def test_recall_of_a_missing_document(self):
        self.assertEqual(metrics.recall_at_k(["a"], "z", 5), 0.0)

    def test_reciprocal_rank(self):
        self.assertAlmostEqual(metrics.reciprocal_rank(["a", "b"], "a"), 1.0)
        self.assertAlmostEqual(metrics.reciprocal_rank(["a", "b"], "b"), 0.5)
        self.assertEqual(metrics.reciprocal_rank(["a"], "z"), 0.0)

    def test_ndcg_matches_the_hand_computation(self):
        self.assertAlmostEqual(metrics.ndcg_at_k(["a"], "a", 5), 1.0)
        self.assertAlmostEqual(metrics.ndcg_at_k(["a", "b"], "b", 5), 1 / math.log2(3))
        self.assertAlmostEqual(metrics.ndcg_at_k(["a", "b"], "b", 1), 0.0)

    def test_summarize_averages_over_questions(self):
        summary = metrics.summarize([["a"], ["b", "a"]], ["a", "a"], 2)
        self.assertEqual(summary["recall@2"], 1.0)
        self.assertAlmostEqual(summary["mrr"], (1.0 + 0.5) / 2)
        self.assertAlmostEqual(
            summary["ndcg@2"], (1.0 + 1 / math.log2(3)) / 2
        )

    def test_mismatched_batches_are_rejected(self):
        with self.assertRaises(ValueError):
            metrics.summarize([["a"]], ["a", "b"], 2)


if __name__ == "__main__":
    unittest.main()
