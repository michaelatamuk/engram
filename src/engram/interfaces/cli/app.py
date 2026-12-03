"""Process-level glue: the ``main`` entry point."""

from __future__ import annotations

import sys

from ... import log
from ...core.errors import EngramError
from . import parser, runtime


def main(argv: list[str] | None = None) -> int:
    runtime._reconfigure_streams()
    args = parser.build_parser().parse_args(argv)
    log.configure(verbose=getattr(args, "verbose", False))
    try:
        return args.func(args)
    except KeyboardInterrupt:
        return 130
    except EngramError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
