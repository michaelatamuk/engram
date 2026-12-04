import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.application.operations.backup.encrypted import (
    MAGIC,
    decrypt,
    encrypt,
)
from engram.core.errors import EngramError


class EncryptedBackupTest(unittest.TestCase):
    def test_round_trip_and_wrong_password(self):
        data = b"secret vault bytes" * 100
        blob = encrypt(data, "correct horse")

        self.assertTrue(blob.startswith(MAGIC))
        self.assertEqual(decrypt(blob, "correct horse"), data)
        with self.assertRaises(EngramError):
            decrypt(blob, "wrong")
        with self.assertRaises(EngramError):
            decrypt(blob[:-1], "correct horse")

    def test_encrypted_backup_restores_into_a_clean_vault(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = replace(
                config.load(home=root / "one"),
                vault=root / "one" / "vault",
                db_path=root / "one" / "data" / "index.db",
                embed_backend="hash",
                embed_dim=32,
                rewrite="off",
            )
            source.vault.mkdir(parents=True)
            (source.vault / "note.md").write_text(
                "# Secret note\n\nBody.", encoding="utf-8"
            )
            archive = root / "backup.enc"

            result = api.backup(source, archive, password="pw")
            self.assertTrue(result["encrypted"])
            self.assertTrue(archive.read_bytes().startswith(MAGIC))

            target = replace(
                config.load(home=root / "two"),
                vault=root / "two" / "vault",
                db_path=root / "two" / "data" / "index.db",
                embed_backend="hash",
                embed_dim=32,
                rewrite="off",
            )
            target.vault.mkdir(parents=True)
            with self.assertRaises(EngramError):
                api.restore(target, archive, password="bad")
            restored = api.restore(target, archive, password="pw")

            self.assertEqual(restored["restored"], 1)
            self.assertEqual(
                (target.vault / "note.md").read_text(encoding="utf-8"),
                "# Secret note\n\nBody.",
            )


if __name__ == "__main__":
    unittest.main()
