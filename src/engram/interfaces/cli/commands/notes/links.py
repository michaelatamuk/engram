"""Backlinks, outgoing links and broken links."""

from __future__ import annotations

from ..... import api, config
from ... import runtime


def _cmd_links(args) -> int:
    cfg = config.load()
    conn = runtime._connect(cfg)

    if args.broken:
        rows = api.broken_links(conn, cfg)
        if not rows:
            print("no broken links")
            return 0
        for row in rows:
            print(f"{row['src']} -> {row['dst']}")
        return 0

    if args.for_path:
        rel = args.for_path
        print(rel)
        for row in api.backlinks(conn, rel):
            print(f"  <- {row['src']}")
        for row in api.outgoing(conn, rel):
            print(f"  -> {row['dst']}")
        return 0

    print("use --for PATH or --broken")
    return 0
