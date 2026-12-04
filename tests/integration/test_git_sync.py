import shutil
import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config


def _git(cwd: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


class GitSyncTest(unittest.TestCase):
    def setUp(self):
        if shutil.which("git") is None:
            self.skipTest("git is not installed")
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.remote = root / "remote.git"
        self.vault = root / "vault"
        self.vault.mkdir()
        _git(root, "init", "--bare", "-b", "main", str(self.remote))
        _git(self.vault, "init", "-b", "main")
        _git(self.vault, "config", "user.email", "engram@example.com")
        _git(self.vault, "config", "user.name", "Engram Test")
        (self.vault / "note.md").write_text("# Note\n", encoding="utf-8")
        self.cfg = replace(
            config.load(home=root),
            vault=self.vault,
            db_path=root / "data" / "index.db",
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_status_and_commit(self):
        status = api.git_status(self.cfg)

        self.assertTrue(status["enabled"])
        self.assertEqual(status["branch"], "main")
        self.assertIn("note.md", status["changed"])

        result = api.git_commit(self.cfg, "first")
        self.assertTrue(result["committed"])
        self.assertEqual(result["status"]["changed"], [])
        self.assertEqual(_git(self.vault, "log", "-1", "--pretty=%s"), "first")

    def test_push_and_pull(self):
        _git(self.vault, "remote", "add", "origin", str(self.remote))
        _git(self.vault, "add", "-A")
        _git(self.vault, "commit", "-m", "init")
        _git(self.vault, "push", "-u", "origin", "main")

        (self.vault / "note.md").write_text("# Changed\n", encoding="utf-8")
        api.git_commit(self.cfg, "local change")
        pushed = api.git_push(self.cfg)
        self.assertEqual(pushed["status"]["ahead"], 0)

        other = Path(self._tmp.name) / "other"
        _git(Path(self._tmp.name), "clone", str(self.remote), str(other))
        _git(other, "config", "user.email", "other@example.com")
        _git(other, "config", "user.name", "Other")
        (other / "note.md").write_text("# From remote\n", encoding="utf-8")
        _git(other, "add", "-A")
        _git(other, "commit", "-m", "remote change")
        _git(other, "push")

        pulled = api.git_pull(self.cfg)
        self.assertIn("From remote", (self.vault / "note.md").read_text())
        self.assertEqual(pulled["status"]["behind"], 0)

    def test_sync_commits_and_pushes(self):
        _git(self.vault, "remote", "add", "origin", str(self.remote))
        _git(self.vault, "add", "-A")
        _git(self.vault, "commit", "-m", "init")
        _git(self.vault, "push", "-u", "origin", "main")
        (self.vault / "note.md").write_text("# Synced\n", encoding="utf-8")

        result = api.git_sync(self.cfg, "sync now")

        self.assertTrue(result["committed"])
        self.assertEqual(result["status"]["changed"], [])
        self.assertEqual(
            _git(self.remote, "log", "main", "-1", "--pretty=%s"), "sync now"
        )

    def test_non_repository_is_disabled(self):
        other = Path(self._tmp.name) / "plain"
        other.mkdir()
        cfg = replace(self.cfg, vault=other)
        self.assertFalse(api.git_status(cfg)["enabled"])
        with self.assertRaises(RuntimeError):
            api.git_commit(cfg)


if __name__ == "__main__":
    unittest.main()
