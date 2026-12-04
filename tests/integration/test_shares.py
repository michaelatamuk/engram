import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.core.errors import EngramError


class ShareLinksTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.cfg = replace(
            config.load(home=root),
            vault=root / "vault",
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=32,
            rewrite="off",
            aliases=root / "missing.toml",
        )
        (self.cfg.vault / "notes").mkdir(parents=True)
        (self.cfg.vault / "notes" / "alpha.md").write_text(
            "# Alpha\n\nShared body.", encoding="utf-8"
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_share_resolves_and_rotates(self):
        first = api.create_share(self.cfg, "notes/alpha.md")
        self.assertEqual(api.resolve_share(self.cfg, first["token"]), "notes/alpha.md")

        second = api.create_share(self.cfg, "notes/alpha.md")
        self.assertNotEqual(first["token"], second["token"])
        with self.assertRaises(EngramError):
            api.resolve_share(self.cfg, first["token"])
        self.assertEqual(api.resolve_share(self.cfg, second["token"]), "notes/alpha.md")

    def test_revoke_and_list(self):
        share = api.create_share(self.cfg, "notes/alpha.md")
        listed = api.list_shares(self.cfg)
        self.assertEqual([item["path"] for item in listed], ["notes/alpha.md"])

        result = api.revoke_share(self.cfg, share["id"])
        self.assertTrue(result["revoked"])
        self.assertEqual(api.list_shares(self.cfg), [])
        with self.assertRaises(EngramError):
            api.resolve_share(self.cfg, share["token"])

    def test_missing_note_cannot_be_shared(self):
        with self.assertRaises(EngramError):
            api.create_share(self.cfg, "notes/missing.md")


if __name__ == "__main__":
    unittest.main()
