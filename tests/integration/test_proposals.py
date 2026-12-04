import tempfile
import unittest
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from engram import api, config
from engram.core.errors import EngramError
from engram.store import sqlite
from engram.store.sqlite import meta as meta_store


class ProposalTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        vault = root / "vault"
        vault.mkdir()

        body = "The Atlas Search index is rebuilt nightly."
        (vault / "dup-one.md").write_text(f"# One\n\n{body}", encoding="utf-8")
        (vault / "dup-two.md").write_text(f"# Two\n\n{body}", encoding="utf-8")
        (vault / "alpha.md").write_text(
            "# Alpha\n\nAtlas Search replaced the old index.", encoding="utf-8"
        )
        (vault / "beta.md").write_text(
            "# Beta\n\nWe benchmarked Atlas Search last week.", encoding="utf-8"
        )

        self.cfg = replace(
            config.load(home=root),
            vault=vault,
            db_path=root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=64,
            rewrite="off",
            aliases=root / "missing.toml",
            memory=True,
        )
        self.conn = sqlite.connect(self.cfg.db_path)
        api.ingest(self.conn, self.cfg)

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_propose_finds_duplicates_and_missing_links(self):
        result = api.propose(self.conn, self.cfg)

        self.assertGreaterEqual(result["merges"], 1)
        self.assertGreaterEqual(result["links"], 1)

        kinds = {row["kind"] for row in api.proposals(self.conn)}
        self.assertEqual(kinds, {"merge", "link"})

    def test_propose_links_similar_notes_without_shared_entities(self):
        (self.cfg.vault / "gamma.md").write_text(
            "# Gamma\n\nThe nightly index rebuild keeps search fast and cheap.",
            encoding="utf-8",
        )
        (self.cfg.vault / "delta.md").write_text(
            "# Delta\n\nA nightly index rebuild keeps retrieval fast and predictable.",
            encoding="utf-8",
        )
        api.ingest(self.conn, self.cfg)
        api.propose(self.conn, self.cfg)

        pairs = {
            frozenset((row["payload"]["src"], row["payload"]["dst"]))
            for row in api.proposals(self.conn)
            if row["kind"] == "link"
        }
        self.assertIn(frozenset(("gamma.md", "delta.md")), pairs)

    def test_link_proposals_stop_at_the_daily_cap(self):
        day = datetime.now(UTC).date().isoformat()
        meta_store.meta_set(self.conn, f"proposals.link.{day}", "20")

        result = api.propose(self.conn, self.cfg)

        self.assertEqual(result["links"], 0)

    def test_agent_write_is_a_pending_proposal_until_accepted(self):
        queued = api.propose_write(
            self.cfg, "inbox/from-agent.md", "# Agent\n\nhello"
        )

        self.assertTrue(queued["created"])
        self.assertEqual(queued["status"], "pending")
        write = next(
            row
            for row in api.proposals(self.conn)
            if row["kind"] == "write"
        )
        self.assertIn("from-agent", write["payload"]["path"])

        api.accept_proposal(self.cfg, write["id"])

        self.assertTrue((self.cfg.vault / "inbox/from-agent.md").is_file())

    def test_agent_memory_waits_for_approval(self):
        queued = api.propose_memory(
            self.cfg,
            "My birthday is July 30.",
            key="birthday",
            remind="07-30",
        )

        self.assertTrue(queued["created"])
        memory = next(
            row
            for row in api.proposals(self.conn)
            if row["kind"] == "memory"
        )
        self.assertFalse((self.cfg.vault / "memory" / "birthday.md").exists())

        api.accept_proposal(self.cfg, memory["id"])

        self.assertTrue((self.cfg.vault / "memory" / "birthday.md").is_file())

    def test_agent_forget_waits_for_approval(self):
        api.remember_fact(
            self.cfg, "My birthday is July 30.", key="birthday"
        )
        queued = api.propose_memory_forget(
            self.cfg, "birthday", "wrong date"
        )

        self.assertTrue(queued["created"])
        proposal = next(
            row
            for row in api.proposals(self.conn)
            if row["kind"] == "memory_forget"
        )
        self.assertTrue((self.cfg.vault / "memory" / "birthday.md").is_file())

        api.accept_proposal(self.cfg, proposal["id"])

        self.assertFalse((self.cfg.vault / "memory" / "birthday.md").exists())
        self.assertTrue(api.why_fact(self.cfg, "birthday")["forgotten"])

    def test_agent_write_rejects_escape_and_large_payloads(self):
        with self.assertRaises(EngramError):
            api.propose_write(self.cfg, "../outside.md", "body")
        with self.assertRaises(EngramError):
            api.propose_write(self.cfg, "inbox/big.md", "x" * 200_001)

    def test_proposing_twice_adds_nothing(self):
        api.propose(self.conn, self.cfg)
        first = len(api.proposals(self.conn))
        api.propose(self.conn, self.cfg)

        self.assertEqual(len(api.proposals(self.conn)), first)

    def test_rejecting_remembers_the_decision(self):
        api.propose(self.conn, self.cfg)
        proposal = api.proposals(self.conn)[0]

        api.reject_proposal(self.cfg, proposal["id"])
        api.propose(self.conn, self.cfg)

        self.assertNotIn(proposal["id"], [row["id"] for row in api.proposals(self.conn)])

    def test_accepting_a_link_appends_a_wikilink(self):
        api.propose(self.conn, self.cfg)
        link = next(row for row in api.proposals(self.conn) if row["kind"] == "link")

        api.accept_proposal(self.cfg, link["id"])

        source = self.cfg.vault / link["payload"]["src"]
        self.assertIn("[[", source.read_text(encoding="utf-8"))

    def test_accepting_a_merge_trashes_the_duplicate(self):
        api.propose(self.conn, self.cfg)
        merge = next(row for row in api.proposals(self.conn) if row["kind"] == "merge")

        api.accept_proposal(self.cfg, merge["id"])

        drop = self.cfg.vault / merge["payload"]["drop"]
        self.assertFalse(drop.exists())
        self.assertTrue(any(merge["payload"]["drop"] in name for name in api.trashed(self.cfg)))

    def test_unknown_proposal_is_an_error(self):
        with self.assertRaises(RuntimeError):
            api.accept_proposal(self.cfg, 9999)


if __name__ == "__main__":
    unittest.main()
