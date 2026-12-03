"""The ``argparse`` surface: the root parser and its command groups."""

from __future__ import annotations

import argparse

from ....version import version_string
from . import indexing, integrations, notes, reading, settings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="engram", description="Personal second brain: markdown in, cited answers out."
    )
    parser.add_argument("--version", action="version", version=version_string())
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="log what happens to stderr"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    indexing.add_parsers(sub)
    notes.add_parsers(sub)
    reading.add_parsers(sub)
    settings.add_parsers(sub)
    integrations.add_parsers(sub)

    return parser
