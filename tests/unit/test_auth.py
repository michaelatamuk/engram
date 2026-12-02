import base64
import unittest

from engram.interfaces.web import auth


def basic(user: str, password: str) -> str:
    return "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()


class AuthTest(unittest.TestCase):
    def test_open_when_no_token_configured(self):
        self.assertTrue(auth.check("", ""))

    def test_missing_header_is_rejected(self):
        self.assertFalse(auth.check("", "secret"))

    def test_matching_password_is_accepted(self):
        self.assertTrue(auth.check(basic("engram", "secret"), "secret"))

    def test_wrong_password_is_rejected(self):
        self.assertFalse(auth.check(basic("engram", "nope"), "secret"))

    def test_username_is_ignored(self):
        self.assertTrue(auth.check(basic("anyone", "secret"), "secret"))

    def test_garbage_header_is_rejected(self):
        self.assertFalse(auth.check("Basic !!!", "secret"))


if __name__ == "__main__":
    unittest.main()
