"""Argparse wiring for settings, backup and export."""

from __future__ import annotations

import argparse

from ..commands import settings


def add_parsers(sub: argparse._SubParsersAction) -> None:
    config_cmd = sub.add_parser("config", help="read and change settings")
    actions = config_cmd.add_subparsers(dest="action", required=True)
    listing = actions.add_parser("list", help="show every setting")
    listing.add_argument("--advanced", action="store_true")
    listing.add_argument("--reveal", action="store_true")
    listing.set_defaults(func=settings._cmd_config)
    getter = actions.add_parser("get", help="show one setting")
    getter.add_argument("key")
    getter.add_argument("--reveal", action="store_true")
    getter.set_defaults(func=settings._cmd_config)
    setter = actions.add_parser("set", help="change one setting")
    setter.add_argument("key")
    setter.add_argument("value")
    setter.set_defaults(func=settings._cmd_config)
    unsetter = actions.add_parser("unset", help="return one setting to default")
    unsetter.add_argument("key")
    unsetter.set_defaults(func=settings._cmd_config)
    exporter = actions.add_parser("export", help="print or write a settings file")
    exporter.add_argument("--out", default=None)
    exporter.set_defaults(func=settings._cmd_config)
    importer = actions.add_parser("import", help="replace settings from a file")
    importer.add_argument("file")
    importer.set_defaults(func=settings._cmd_config)

    backup = sub.add_parser("backup", help="zip the vault with checksums")
    backup.add_argument("target", nargs="?", default="engram-backup.zip")
    backup.add_argument("--with-index", action="store_true")
    backup.add_argument(
        "--encrypt",
        action="store_true",
        help="password-protect the archive (ENGRAM_BACKUP_PASSWORD)",
    )
    backup.set_defaults(func=settings._cmd_backup)
    export = sub.add_parser("export", help="export the vault, a note or a digest")
    export.add_argument("--vault", nargs="?", const="", default=None)
    export.add_argument("--note", default=None)
    export.add_argument("--digest", action="store_true")
    export.add_argument(
        "--site", action="store_true", help="export a read-only HTML site zip"
    )
    export.add_argument("--html", action="store_true")
    export.add_argument("--out", default=None)
    export.set_defaults(func=settings._cmd_export)
