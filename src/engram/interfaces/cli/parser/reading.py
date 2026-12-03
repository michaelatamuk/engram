"""Argparse wiring for reading, imports and research."""

from __future__ import annotations

import argparse

from ..commands import reading


def add_parsers(sub: argparse._SubParsersAction) -> None:
    importer = sub.add_parser(
        "import", help="import a markdown folder, .enex, Roam JSON or HTML/zip"
    )
    importer.add_argument("path")
    importer.add_argument("--to", default=None, help="target folder inside the vault")
    importer.set_defaults(func=reading._cmd_import)

    readwise = sub.add_parser("readwise", help="import Readwise CSV or JSON")
    readwise.add_argument("file")
    readwise.set_defaults(func=reading._cmd_readwise)

    audio = sub.add_parser("audio", help="transcribe a recording into the inbox")
    audio.add_argument("file")
    audio.add_argument("--title", default=None)
    audio.add_argument("--tag", action="append", default=[])
    audio.set_defaults(func=reading._cmd_audio)

    dig = sub.add_parser("digest", help="what to look at today")
    dig.add_argument("--write", action="store_true", help="write notes/digest/<date>.md")
    dig.add_argument("--json", action="store_true")
    dig.add_argument(
        "--send", action="store_true", help="send to Telegram (needs env credentials)"
    )
    dig.set_defaults(func=reading._cmd_digest)

    rel = sub.add_parser("related", help="notes near this one")
    rel.add_argument("path")
    rel.add_argument("-k", type=int, default=5)
    rel.set_defaults(func=reading._cmd_related)

    saved = sub.add_parser("saved", help="saved searches")
    saved.add_argument("--add", default=None)
    saved.add_argument("--query", default=None)
    saved.add_argument("--remove", default=None)
    saved.add_argument(
        "--frequency", choices=["off", "daily", "weekly"], default="off"
    )
    saved.set_defaults(func=reading._cmd_saved)

    research = sub.add_parser("research", help="run scheduled saved searches")
    research.add_argument("--name", default=None)
    research.add_argument("--force", action="store_true")
    research.set_defaults(func=reading._cmd_research)
