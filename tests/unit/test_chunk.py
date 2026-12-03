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

    def test_code_fence_is_never_split(self):
        code = "```python\n" + "\n".join(f"x{i} = {i}" for i in range(40)) + "\n```"
        self.assertGreater(len(code), 100)

        pieces = list(chunk.windows(code, size=100, overlap=0))

        self.assertEqual(len(pieces), 1)
        self.assertTrue(pieces[0].startswith("```python"))
        self.assertTrue(pieces[0].rstrip().endswith("```"))

    def test_small_blocks_are_packed_together(self):
        text = "one\n\ntwo\n\nthree"
        pieces = list(chunk.windows(text, size=100, overlap=0))
        self.assertEqual(pieces, ["one\n\ntwo\n\nthree"])


if __name__ == "__main__":
    unittest.main()
