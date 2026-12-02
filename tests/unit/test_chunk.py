import unittest

from engram.core import chunk


class ChunkTest(unittest.TestCase):
    def test_heading_path_is_prefixed(self):
        parts = chunk.split("# A\n\ntext\n\n## B\n\nmore", size=100, overlap=0)
        self.assertEqual([p.heading for p in parts], ["A", f"A{chunk.SEPARATOR}B"])
        self.assertTrue(parts[1].text.startswith(f"A{chunk.SEPARATOR}B"))

    def test_front_matter_is_stripped(self):
        self.assertEqual(chunk.strip_front_matter("---\na: 1\n---\nbody"), "body")

    def test_long_section_is_windowed(self):
        parts = chunk.split("x" * 500, size=200, overlap=50)
        self.assertGreater(len(parts), 1)
        self.assertTrue(all(piece.text.strip() for piece in parts))
        self.assertTrue(parts[0].text.startswith("x" * 200))

    def test_empty_markdown_yields_nothing(self):
        self.assertEqual(chunk.split("   \n\n  "), [])

    def test_windows_do_not_loop_on_bad_overlap(self):
        pieces = list(chunk.windows("x" * 300, size=100, overlap=500))
        self.assertEqual(len(pieces), 3)


if __name__ == "__main__":
    unittest.main()
