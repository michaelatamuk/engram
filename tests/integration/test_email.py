import tempfile
import unittest
from dataclasses import replace
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import patch

from engram import api, config
from engram.core.errors import EngramError

IMAP = "engram.application.library.email_capture.imaplib.IMAP4_SSL"


class FakeIMAP:
    def __init__(self, messages: list[bytes]) -> None:
        self.messages = messages
        self.logged_out = False
        self.starttls_called = False

    def starttls(self):
        self.starttls_called = True
        return "OK", [b""]

    def login(self, user: str, password: str):
        self.user = user
        return "OK", [b""]

    def select(self, folder: str, readonly: bool = False):
        self.folder = folder
        return "OK", [b"2"]

    def search(self, charset, criteria):
        numbers = " ".join(str(i) for i in range(1, len(self.messages) + 1))
        return "OK", [numbers.encode()]

    def fetch(self, number, what):
        raw = self.messages[int(number) - 1]
        return "OK", [(f"1 (RFC822 {{{len(raw)}}}".encode(), raw)]

    def logout(self):
        self.logged_out = True
        return "BYE", [b""]


def _message(mid: str, subject: str, body: str) -> bytes:
    message = EmailMessage()
    message["Message-ID"] = mid
    message["Subject"] = subject
    message["From"] = "Ada <ada@example.com>"
    message["To"] = "me@example.com"
    message["Date"] = "Thu, 04 Dec 2026 10:00:00 +0000"
    message.set_content(body)
    return message.as_bytes()


def _invite_message(
    message_id: str = "<invite@example.com>",
    sequence: int = 1,
    status: str = "CONFIRMED",
) -> bytes:
    ics = (
        "BEGIN:VCALENDAR\n"
        "BEGIN:VEVENT\n"
        "UID:meeting-1@example.com\n"
        f"SEQUENCE:{sequence}\n"
        f"STATUS:{status}\n"
        "RRULE:FREQ=WEEKLY\n"
        "SUMMARY:Design review\n"
        "DTSTART:20261205T090000Z\n"
        "DTEND:20261205T100000Z\n"
        "ORGANIZER;CN=Ada:mailto:ada@example.com\n"
        "ATTENDEE;CN=Bob:mailto:bob@example.com\n"
        "ATTENDEE;CN=Cy:mailto:cy@example.com\n"
        "LOCATION:Room 4\n"
        "DESCRIPTION:Agenda\\nAction: send the deck\\nTODO: book the room\n"
        "END:VEVENT\n"
        "END:VCALENDAR\n"
    )
    message = EmailMessage()
    message["Message-ID"] = message_id
    message["Subject"] = "Invitation: Design review"
    message["From"] = "Ada <ada@example.com>"
    message.set_content("Invite attached.")
    message.add_attachment(
        ics.encode(),
        maintype="text",
        subtype="calendar",
        filename="invite.ics",
    )
    return message.as_bytes()


class EmailCaptureTest(unittest.TestCase):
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
            imap_host="imap.example.com",
            imap_port=993,
            imap_user="me@example.com",
            imap_password="secret",
            imap_folder="INBOX",
            email_limit=20,
        )
        self.cfg.vault.mkdir(parents=True)

    def tearDown(self):
        self._tmp.cleanup()

    def test_pull_writes_markdown_and_dedupes(self):
        box = FakeIMAP(
            [
                _message("<one@example.com>", "Hello there", "First line."),
                _message("<two@example.com>", "Second message", "Second line."),
            ]
        )
        with patch(IMAP, return_value=box):
            first = api.pull_email(self.cfg)
            second = api.pull_email(self.cfg)

        self.assertEqual(
            first,
            {
                "checked": 2,
                "imported": 2,
                "skipped": 0,
                "meetings": 0,
                "attachments": 0,
            },
        )
        self.assertEqual(
            second,
            {
                "checked": 2,
                "imported": 0,
                "skipped": 2,
                "meetings": 0,
                "attachments": 0,
            },
        )
        files = sorted((self.cfg.vault / "inbox" / "email").glob("*.md"))
        self.assertEqual(len(files), 2)
        text = "\n".join(
            path.read_text(encoding="utf-8") for path in files
        )
        self.assertIn("type: email", text)
        self.assertIn("message_id:", text)
        self.assertIn("First line.", text)
        self.assertIn("Second line.", text)

    def test_repeated_subject_creates_a_thread_note(self):
        box = FakeIMAP(
            [
                _message("<one@example.com>", "Index decision", "First line."),
                _message("<two@example.com>", "Re: Index decision", "Second line."),
            ]
        )
        with patch(IMAP, return_value=box):
            result = api.pull_email(self.cfg)

        self.assertEqual(result["imported"], 2)
        threads = list(
            (self.cfg.vault / "inbox" / "email" / "threads").glob("*.md")
        )
        self.assertEqual(len(threads), 1)
        text = threads[0].read_text(encoding="utf-8")
        self.assertIn("type: email_thread", text)
        self.assertIn("First line.", text)
        self.assertIn("Second line.", text)

    def test_html_only_message_is_stripped(self):
        message = EmailMessage()
        message["Message-ID"] = "<html@example.com>"
        message["Subject"] = "HTML mail"
        message.set_content("<p>Hello <b>html</b>.</p>", subtype="html")
        box = FakeIMAP([message.as_bytes()])
        with patch(IMAP, return_value=box):
            result = api.pull_email(self.cfg)

        self.assertEqual(result["imported"], 1)
        files = list((self.cfg.vault / "inbox" / "email").glob("*.md"))
        text = files[0].read_text(encoding="utf-8")
        self.assertIn("Hello html", text)
        self.assertNotIn("<p>", text)

    def test_calendar_invite_becomes_a_meeting_note(self):
        box = FakeIMAP([_invite_message()])
        with patch(IMAP, return_value=box):
            result = api.pull_email(self.cfg)

        self.assertEqual(result["imported"], 1)
        self.assertEqual(result["meetings"], 1)
        files = list((self.cfg.vault / "inbox" / "meetings").glob("*.md"))
        self.assertEqual(len(files), 1)
        text = files[0].read_text(encoding="utf-8")
        self.assertIn("type: meeting", text)
        self.assertIn("Design review", text)
        self.assertIn("organizer: ada@example.com", text)
        self.assertIn("bob@example.com", text)
        self.assertIn("status: confirmed", text)
        self.assertIn("sequence: 1", text)
        self.assertIn("rrule: FREQ=WEEKLY", text)
        self.assertIn("start: '2026-12-05T09:00:00Z'", text)
        self.assertIn("- [ ] send the deck", text)
        self.assertIn("- [ ] book the room", text)

    def test_non_tls_port_uses_starttls(self):
        box = FakeIMAP([_message("<starttls@example.com>", "TLS", "Body.")])
        cfg = replace(self.cfg, imap_port=143)
        with patch(
            "engram.application.library.email_capture.imaplib.IMAP4",
            return_value=box,
        ):
            result = api.pull_email(cfg)

        self.assertEqual(result["imported"], 1)
        self.assertTrue(box.starttls_called)

    def test_cancelled_invite_updates_the_same_meeting(self):
        box = FakeIMAP(
            [
                _invite_message("<one@example.com>", sequence=1),
                _invite_message(
                    "<two@example.com>", sequence=2, status="CANCELLED"
                ),
            ]
        )
        with patch(IMAP, return_value=box):
            result = api.pull_email(self.cfg)

        self.assertEqual(result["meetings"], 1)
        files = list((self.cfg.vault / "inbox" / "meetings").glob("*.md"))
        self.assertEqual(len(files), 1)
        text = files[0].read_text(encoding="utf-8")
        self.assertIn("status: cancelled", text)
        self.assertIn("sequence: 2", text)
        self.assertIn("Cancelled.", text)
        self.assertIn("cancelled", text)

    def test_stale_invite_sequence_does_not_overwrite(self):
        box = FakeIMAP(
            [
                _invite_message(
                    "<late@example.com>", sequence=1, status="CANCELLED"
                ),
                _invite_message("<new@example.com>", sequence=3),
            ]
        )
        with patch(IMAP, return_value=box):
            api.pull_email(self.cfg)

        text = next(
            (self.cfg.vault / "inbox" / "meetings").glob("*.md")
        ).read_text(encoding="utf-8")
        self.assertIn("status: confirmed", text)
        self.assertIn("sequence: 3", text)

    def test_attachment_is_saved_and_linked(self):
        message = EmailMessage()
        message["Message-ID"] = "<file@example.com>"
        message["Subject"] = "Report"
        message.set_content("See attached.")
        message.add_attachment(
            b"%PDF-1.4 test",
            maintype="application",
            subtype="pdf",
            filename="report.pdf",
        )
        box = FakeIMAP([message.as_bytes()])
        with patch(IMAP, return_value=box):
            result = api.pull_email(self.cfg)

        self.assertEqual(result["attachments"], 1)
        saved = list((self.cfg.vault / "attachments").glob("*-report.pdf"))
        self.assertEqual(len(saved), 1)
        mail = next((self.cfg.vault / "inbox" / "email").glob("*.md"))
        self.assertIn("report.pdf", mail.read_text(encoding="utf-8"))

    def test_missing_imap_settings_raise(self):
        cfg = replace(self.cfg, imap_host="")
        with self.assertRaises(EngramError):
            api.pull_email(cfg)


if __name__ == "__main__":
    unittest.main()
