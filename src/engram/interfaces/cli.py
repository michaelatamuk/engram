"""Command line: engram ingest | find | ask | stats | reset | serve | mcp."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

from .. import __version__, api, config, log
from ..core.errors import EngramError
from ..store import sqlite

ARROW = "\u203a"
DASH = "\u2014"


def _git_sha() -> str:
    """Short commit when running from a checkout; unknown once installed."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=Path(__file__).resolve().parents[3],
            capture_output=True,
            text=True,
            timeout=2,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return result.stdout.strip() if result.returncode == 0 else "unknown"


def _version() -> str:
    return f"engram {__version__} ({_git_sha()})"


def _reconfigure_streams() -> None:
    """Windows consoles default to a legacy code page; never crash on output."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def _connect(cfg):
    return sqlite.connect(cfg.db_path)


def _cmd_ingest(args) -> int:
    cfg = config.load()
    conn = _connect(cfg)
    if args.reset:
        sqlite.reset(conn)
        print("index reset")

    counters = api.ingest(conn, cfg, full=args.full, reconcile=not args.no_reconcile)
    print(
        f"\n{counters['new']} new, {counters['updated']} updated, "
        f"{counters['unchanged']} unchanged, {counters['emptied']} emptied, "
        f"{counters['removed']} removed, {counters['renamed']} renamed, "
        f"{counters['chunks']} chunks indexed"
    )
    return 0


def _cmd_find(args) -> int:
    cfg = config.load()
    hits = api.search(_connect(cfg), cfg, args.query, k=args.k)
    if not hits:
        print("nothing found")
        return 1
    for hit in hits:
        heading = hit["heading"] or DASH
        print(f"{hit['cosine']:.3f}  {hit['path']} {ARROW} {heading}")
        print(f"       {hit['snippet'][:200]}\n")
    return 0


def _cmd_ask(args) -> int:
    cfg = config.load()
    result = api.answer(_connect(cfg), cfg, args.question, k=args.k)
    print(result["answer"])
    if result["sources"]:
        print("\nsources:")
        for source in result["sources"]:
            heading = source["heading"] or DASH
            print(f"  [{source['n']}] {source['path']} {ARROW} {heading}")
    return 0


def _cmd_stats(_args) -> int:
    cfg = config.load()
    conn = _connect(cfg)
    data = api.stats(conn, cfg)
    print(f"vault     {data['vault']}")
    print(f"index     {data['index']}")
    print(f"embedder  {data['embedder']}")
    print(f"files     {data['files']}")
    print(f"chunks    {data['chunks']}")
    print(f"vectors   {data['vectors']}")
    return 0


def _cmd_reset(_args) -> int:
    sqlite.reset(_connect(config.load()))
    print("index reset; vault untouched")
    return 0


def _cmd_serve(args) -> int:
    from .web.server import serve

    serve(host=args.host, port=args.port, open_browser=args.open)
    return 0


def _cmd_mcp(_args) -> int:
    from .mcp.server import serve

    serve()
    return 0


def _cmd_doctor(_args) -> int:
    from .doctor import FAIL, run

    checks = run(config.load())
    width = max(len(check.name) for check in checks)
    for check in checks:
        print(f"{check.name:<{width}}  {check.status:<4}  {check.detail}")
    return 1 if any(check.status == FAIL for check in checks) else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="engram", description="Personal second brain: markdown in, cited answers out."
    )
    parser.add_argument("--version", action="version", version=_version())
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="log what happens to stderr"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest", help="index the vault")
    ingest.add_argument("--full", action="store_true", help="re-chunk every file")
    ingest.add_argument("--reset", action="store_true", help="wipe the index first")
    ingest.add_argument(
        "--no-reconcile",
        action="store_true",
        help="keep index entries whose files no longer exist in the vault",
    )
    ingest.set_defaults(func=_cmd_ingest)

    find = sub.add_parser("find", help="search without the model")
    find.add_argument("query")
    find.add_argument("-k", type=int, default=5)
    find.set_defaults(func=_cmd_find)

    ask = sub.add_parser("ask", help="answer with citations")
    ask.add_argument("question")
    ask.add_argument("-k", type=int, default=6)
    ask.set_defaults(func=_cmd_ask)

    sub.add_parser("stats", help="show index stats").set_defaults(func=_cmd_stats)
    sub.add_parser("doctor", help="check the environment").set_defaults(func=_cmd_doctor)
    sub.add_parser("reset", help="wipe the index").set_defaults(func=_cmd_reset)
    sub.add_parser("mcp", help="serve over MCP").set_defaults(func=_cmd_mcp)

    serve = sub.add_parser("serve", help="local web UI")
    serve.add_argument(
        "--host", default=os.getenv("ENGRAM_HOST", "127.0.0.1"),
        help="bind address; use 0.0.0.0 in a container",
    )
    serve.add_argument(
        "--port", type=int, default=int(os.getenv("ENGRAM_PORT", 7843)),
        help="0 picks any free port (default 7843, or ENGRAM_PORT)",
    )
    serve.add_argument("--open", action="store_true", help="open the browser")
    serve.set_defaults(func=_cmd_serve)

    return parser


def main(argv: list[str] | None = None) -> int:
    _reconfigure_streams()
    args = build_parser().parse_args(argv)
    log.configure(verbose=getattr(args, "verbose", False))
    try:
        return args.func(args)
    except KeyboardInterrupt:
        return 130
    except EngramError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
