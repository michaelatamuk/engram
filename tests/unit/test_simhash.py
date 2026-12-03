import unittest

from engram.core import simhash


class SimhashTest(unittest.TestCase):
    def test_identical_text_has_zero_distance(self):
        left = simhash.simhash("the backup runs nightly and alerts on failure")
        right = simhash.simhash("the backup runs nightly and alerts on failure")
        self.assertEqual(simhash.hamming(left, right), 0)

    def test_unrelated_text_is_far_apart(self):
        left = simhash.simhash("kubernetes cluster rollout in three regions")
        right = simhash.simhash("sourdough starter needs feeding every day")
        self.assertGreater(simhash.hamming(left, right), 10)

    def test_signed_storage_preserves_distance(self):
        left = simhash.simhash("backup policy and restore checks")
        right = simhash.simhash("backup policy and restore drill")
        self.assertEqual(
            simhash.hamming(simhash.to_signed(left), simhash.to_signed(right)),
            simhash.hamming(left, right),
        )

    def test_signed_values_fit_in_a_sqlite_integer(self):
        for text in ("a", "b", "longer text with many words in it"):
            value = simhash.to_signed(simhash.simhash(text))
            self.assertGreaterEqual(value, -(2**63))
            self.assertLess(value, 2**63)

    def test_dedupe_keeps_the_first_of_a_group(self):
        group = simhash.simhash("identical passage")
        other = simhash.simhash("a completely different passage about bread")
        items = [
            {"id": 1, "simhash": group},
            {"id": 2, "simhash": group},
            {"id": 3, "simhash": other},
        ]
        kept = simhash.dedupe(items)
        self.assertEqual([item["id"] for item in kept], [1, 3])

    def test_items_without_a_fingerprint_are_kept(self):
        items = [{"id": 1, "simhash": None}, {"id": 2, "simhash": None}]
        self.assertEqual(len(simhash.dedupe(items)), 2)


if __name__ == "__main__":
    unittest.main()
