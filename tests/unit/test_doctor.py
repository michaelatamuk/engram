import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.interfaces import doctor
from engram.store import sqlite


def make_cfg(root: Path, dim: int = 64):
    return replace(
        config.load(home=root),
        vault=root / "vault",
        db_path=root / "data" / "index.db",
        embed_backend="hash",
        embed_dim=dim,
        token="",
        # Explicit loopback port: refused immediately, no DNS, no 2 s timeout.
        llm_base_url="http://127.0.0.1:9/v1",
        embed_base_url="http://127.0.0.1:9/v1",
    )


class DoctorTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_healthy_environment_has_no_failures(self):
        cfg = make_cfg(self.root)
        (cfg.vault).mkdir(parents=True)
        (cfg.vault / "note.md").write_text("# Note\n\ntext", encoding="utf-8")

        conn = sqlite.connect(cfg.db_path)
        api.ingest(conn, cfg)
        conn.close()

        checks = doctor.run(cfg)
        by_name = {check.name: check for check in checks}

        self.assertEqual(by_name["python"].status, doctor.OK)
        self.assertEqual(by_name["vault"].status, doctor.OK)
        self.assertEqual(by_name["index"].status, doctor.OK)
        self.assertEqual(by_name["embedder"].status, doctor.OK)
        self.assertNotEqual(doctor.worst(checks), doctor.FAIL)

    def test_model_mismatch_is_reported(self):
        cfg = make_cfg(self.root, dim=64)
        cfg.vault.mkdir(parents=True)
        (cfg.vault / "note.md").write_text("# Note\n\ntext", encoding="utf-8")

        conn = sqlite.connect(cfg.db_path)
        api.ingest(conn, cfg)
        conn.close()

        checks = {check.name: check for check in doctor.run(make_cfg(self.root, dim=128))}
        self.assertEqual(checks["embedder"].status, doctor.FAIL)
        self.assertIn("index built with", checks["embedder"].detail)

    def test_vault_that_is_a_file_fails(self):
        cfg = make_cfg(self.root)
        cfg.vault.parent.mkdir(parents=True, exist_ok=True)
        cfg.vault.write_text("not a directory", encoding="utf-8")

        checks = {check.name: check for check in doctor.run(cfg)}
        self.assertEqual(checks["vault"].status, doctor.FAIL)


if __name__ == "__main__":
    unittest.main()
