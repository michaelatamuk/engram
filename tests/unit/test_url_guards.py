import unittest

from engram.core.errors import EngramError
from engram.parse import url


class UrlGuardTest(unittest.TestCase):
    def test_file_scheme_is_refused(self):
        with self.assertRaises(EngramError):
            url.check_url("file:///etc/passwd")

    def test_loopback_is_refused(self):
        with self.assertRaises(EngramError):
            url.check_url("http://127.0.0.1:8080/admin")

    def test_private_ranges_are_refused(self):
        for address in ("http://10.0.0.1/", "http://192.168.1.1/", "http://172.16.0.1/"):
            with self.subTest(address=address), self.assertRaises(EngramError):
                url.check_url(address)

    def test_link_local_metadata_is_refused(self):
        with self.assertRaises(EngramError):
            url.check_url("http://169.254.169.254/latest/meta-data/")

    def test_missing_host_is_refused(self):
        with self.assertRaises(EngramError):
            url.check_url("http:///path")

    def test_a_public_literal_address_passes(self):
        url.check_url("https://93.184.216.34/")

    def test_html_fallback_strips_scripts_and_tags(self):
        raw = (
            "<html><head><title>T</title><script>alert(1)</script></head>"
            "<body><p>Hello <b>world</b></p></body></html>"
        )
        self.assertEqual(url._plain_text(raw), "T Hello world")


if __name__ == "__main__":
    unittest.main()
