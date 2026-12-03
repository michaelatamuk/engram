"""Process-level glue: streams, connections and the ``main`` entry point."""

from __future__ import annotations

import sys

from ... import log
from ...core.errors import EngramError
from ...store import sqlite
from . import parser


def _reconfigure_streams() -> None:
    """Windows consoles default to a legacy code page; never crash on output."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def _connect(cfg):
    return sqlite.connect(cfg.db_path)


def main(argv: list[str] | None = None) -> int:
    _reconfigure_streams()
    args = parser.build_parser().parse_args(argv)
    log.configure(verbose=getattr(args, "verbose", False))
    try:
        return args.func(args)
    except KeyboardInterrupt:
        return 130
    except EngramError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
