import unittest

from engram.core import errors


class ErrorTest(unittest.TestCase):
    def test_every_error_is_a_runtime_error(self):
        # Existing `except RuntimeError` call sites keep working during migration.
        for cls in (
            errors.ConfigError,
            errors.VaultMissing,
            errors.IndexStale,
            errors.ModelUnavailable,
            errors.Conflict,
        ):
            self.assertTrue(issubclass(cls, RuntimeError))

    def test_message_survives_as_text(self):
        exc = errors.IndexStale("index was built with another model")
        self.assertIn("another model", str(exc))

    def test_base_class_catches_specific_ones(self):
        with self.assertRaises(errors.EngramError):
            raise errors.Conflict("file changed since it was read")


if __name__ == "__main__":
    unittest.main()
