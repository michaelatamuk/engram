import json
import tempfile
import unittest
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from engram import api, config
from engram.store import sqlite
from engram.store.sqlite import memory as memory_store

NOW = datetime.now(UTC).isoformat(timespec="seconds")


class AgentSummaryTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.cfg = replace(
            config.load(home=root),
            vault=root / "vault",
            db_path=root / "data" / "index.db",
        )
        self.cfg.vault.mkdir(parents=True)

    def tearDown(self):
        self._tmp.cleanup()

    def _add(self, conn, tool, agent, ok, duration):
        memory_store.add_event(
            conn,
            NOW,
            "mcp.tool",
            tool,
            json.dumps(
                {
                    "agent": agent,
                    "transport": "http",
                    "ok": ok,
                    "duration_ms": duration,
                }
            ),
        )

    def test_totals_latency_and_groups(self):
        conn = sqlite.connect(self.cfg.db_path)
        try:
            self._add(conn, "search_notes", "laptop", True, 10)
            self._add(conn, "search_notes", "laptop", True, 30)
            self._add(conn, "read_note", "phone", False, 100)
            conn.commit()
            summary = api.agent_summary(conn)
        finally:
            conn.close()

        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["errors"], 1)
        self.assertEqual(summary["today"], 3)
        self.assertEqual(summary["p50_ms"], 30.0)
        self.assertEqual(summary["p95_ms"], 100.0)
        self.assertEqual(summary["by_tool"][0]["name"], "search_notes")
        self.assertEqual(summary["by_tool"][0]["calls"], 2)
        agents = {item["name"]: item for item in summary["by_agent"]}
        self.assertEqual(agents["phone"]["errors"], 1)
        self.assertEqual(agents["laptop"]["calls"], 2)


if __name__ == "__main__":
    unittest.main()
