import unittest

from engram.store import vectors


class VectorTest(unittest.TestCase):
    def test_pack_roundtrip(self):
        original = [0.1, -0.25, 3.5]
        restored = vectors.unpack(vectors.pack(original))
        for expected, actual in zip(original, restored, strict=True):
            self.assertAlmostEqual(expected, actual, places=6)

    def test_cosine_of_identical_rows(self):
        scores = vectors.cosine([1.0, 0.0], [[1.0, 0.0], [0.0, 1.0]])
        self.assertAlmostEqual(scores[0], 1.0, places=6)
        self.assertAlmostEqual(scores[1], 0.0, places=6)

    def test_empty_matrix(self):
        self.assertEqual(vectors.cosine([1.0], []), [])

    def test_dimension_mismatch_is_loud(self):
        with self.assertRaises(ValueError):
            vectors.cosine([1.0], [[1.0, 2.0]])


if __name__ == "__main__":
    unittest.main()
