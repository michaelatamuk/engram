import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.core.errors import EngramError
from engram.interfaces.mcp_http import _Guard
from engram.store import sqlite


class McpTokenTest(unittest.TestCase):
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
        )
        self.cfg.vault.mkdir(parents=True)

    def tearDown(self):
        self._tmp.cleanup()

    def test_create_list_resolve_and_revoke(self):
        created = api.create_token(
            self.cfg, "laptop-agent", "read,propose"
        )

        self.assertTrue(created["token"].startswith("engram_"))
        self.assertEqual(created["scopes"], ["read", "propose"])
        self.assertEqual(created["fact_scopes"], ["user"])
        listed = api.list_tokens(self.cfg)
        self.assertEqual(listed[0]["name"], "laptop-agent")
        self.assertFalse(listed[0]["revoked"])

        resolved = api.resolve_token(self.cfg, created["token"])
        self.assertEqual(resolved["scopes"], ["read", "propose"])
        self.assertEqual(resolved["fact_scopes"], ["user"])

        api.bump_mcp_call(self.cfg, "laptop-agent")
        api.bump_mcp_call(self.cfg, "laptop-agent")
        self.assertEqual(api.list_tokens(self.cfg)[0]["calls_today"], 2)
        self.assertFalse(api.list_tokens(self.cfg)[0]["last_used"] == "")

        api.revoke_token(self.cfg, "laptop-agent")
        self.assertIsNone(api.resolve_token(self.cfg, created["token"]))
        self.assertTrue(api.list_tokens(self.cfg)[0]["revoked"])

    def test_only_the_hash_is_stored(self):
        created = api.create_token(self.cfg, "hash-only", "read")
        conn = sqlite.connect(self.cfg.db_path)
        try:
            row = conn.execute(
                "SELECT token_hash FROM mcp_tokens WHERE name = ?",
                ("hash-only",),
            ).fetchone()
        finally:
            conn.close()

        self.assertNotEqual(row["token_hash"], created["token"])
        self.assertEqual(len(row["token_hash"]), 64)

    def test_fact_scopes_are_stored_and_resolved(self):
        created = api.create_token(
            self.cfg,
            "project-agent",
            "read",
            fact_scopes="user,project:engram",
        )

        self.assertEqual(created["fact_scopes"], ["project:engram", "user"])
        resolved = api.resolve_token(self.cfg, created["token"])
        self.assertEqual(resolved["fact_scopes"], ["project:engram", "user"])

    def test_scopeless_and_duplicate_tokens_are_refused(self):
        with self.assertRaises(EngramError):
            api.create_token(self.cfg, "bad", "propose")
        with self.assertRaises(EngramError):
            api.create_token(self.cfg, "bad", "read,admin")
        api.create_token(self.cfg, "dupe", "read")
        with self.assertRaises(EngramError):
            api.create_token(self.cfg, "dupe", "read")

    def test_guard_selects_the_token_scopes(self):
        read_only = api.create_token(self.cfg, "reader", "read")
        full = api.create_token(self.cfg, "writer", "read,propose")
        guard = _Guard(
            None, "", {"read", "propose"}, cfg=self.cfg
        )

        self.assertEqual(
            guard._scopes(f"Bearer {read_only['token']}"), {"read"}
        )
        self.assertEqual(
            guard._scopes(f"Bearer {full['token']}"),
            {"read", "propose"},
        )
        self.assertEqual(
            guard._identity(f"Bearer {read_only['token']}"),
            ("reader", {"read"}, {"user"}),
        )


if __name__ == "__main__":
    unittest.main()
