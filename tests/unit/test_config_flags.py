import os
import unittest
from pathlib import Path
from unittest.mock import patch

from engram import config

FLAGS = ("ENGRAM_RERANK", "ENGRAM_MEMORY", "ENGRAM_GRAPH", "ENGRAM_PWA")


class FlagTest(unittest.TestCase):
    def test_features_default_to_off_where_costly(self):
        with patch.dict(os.environ, {}, clear=True):
            cfg = config.load(home=Path.cwd())
        self.assertFalse(cfg.rerank)
        self.assertTrue(cfg.memory)
        self.assertTrue(cfg.graph)
        self.assertTrue(cfg.pwa)

    def test_rerank_accepts_a_backend_name(self):
        with patch.dict(os.environ, {"ENGRAM_RERANK": "fake"}, clear=True):
            cfg = config.load(home=Path.cwd())
        self.assertTrue(cfg.rerank)
        self.assertEqual(cfg.rerank_backend, "fake")

    def test_off_values_are_understood(self):
        values = {
            "ENGRAM_RERANK": "off",
            "ENGRAM_MEMORY": "0",
            "ENGRAM_GRAPH": "false",
            "ENGRAM_PWA": "no",
        }
        with patch.dict(os.environ, values, clear=True):
            cfg = config.load(home=Path.cwd())
        self.assertFalse(cfg.rerank)
        self.assertFalse(cfg.memory)
        self.assertFalse(cfg.graph)
        self.assertFalse(cfg.pwa)

    def test_anything_else_is_on(self):
        with patch.dict(os.environ, {"ENGRAM_MEMORY": "1"}, clear=True):
            cfg = config.load(home=Path.cwd())
        self.assertTrue(cfg.memory)


if __name__ == "__main__":
    unittest.main()
