"""Command line interface: engram ingest | find | ask | stats | reset | mcp."""

from __future__ import annotations

import argparse
import os
import sys

from . import __version__, ask as ask_mod, config, db
from .ingest import ingest as run_ingest
from .search import search as run_search

# Windows consoles default to a legacy code page; never crash on output.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def _cmd_ingest(args) -> int:
    cfg = config.load()
    conn = db.connect(cfg.db_path)
    if args.reset:
        db.reset(conn)
        print("index reset")
    counters = run_ingest(conn, cfg, full=args.full)
    print(
        f"\n{counters['new']} new, {counters['updated']} updated, "
        f"{counters['unchanged']} unchanged, {counters['skipped']} skipped, "
        f"{counters['chunks']} chunks indexed"
    )
    return 0


def _cmd_find(args) -> int:
    conn = db.connect()
    hits = run_search(conn, args.query, k=args.k)
    if not hits:
        print("nothing found")
        return 1
    for hit in hits:
        print(f"{hit['cosine']:.3f}  {hit['path']} › {hit['heading'] or '—'}")
        print(f"       {hit['snippet'][:200]}\n")
    return 0


def _cmd_ask(args) -> int:
    conn = db.connect()
    result = ask_mod.ask(conn, args.question, k=args.k)
    print(result["answer"])
    if result["sources"]:
        print("\nsources:")
        for source in result["sources"]:
            print(f"  [{source['n']}] {source['path']} › {source['heading'] or '—'}")
    return 0


def _cmd_stats(_args) -> int:
    cfg = config.load()
    conn = db.connect(cfg.db_path)
    counts = db.stats(conn)
    print(f"vault     {cfg.vault}")
    print(f"index     {cfg.db_path}")
    print(f"embedder  {cfg.embed_backend}:{cfg.embed_model} ({cfg.embed_dim}d)")
    for key, value in counts.items():
        print(f"{key:<9} {value}")
    return 0


def _cmd_reset(_args) -> int:
    conn = db.connect()
    db.reset(conn)
    print("index reset; vault untouched")
    return 0


def _cmd_mcp(_args) -> int:
    from mcp_server import serve

    serve()
    return 0


def _cmd_serve(args) -> int:
    from .web import serve

    serve(host=args.host, port=args.port, open_browser=args.open)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="engram", description="Personal second brain: markdown in, cited answers out."
    )
    parser.add_argument("--version", action="version", version=f"engram {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest", help="index the vault")
    ingest.add_argument("--full", action="store_true", help="re-chunk every file")
    ingest.add_argument("--reset", action="store_true", help="wipe the index first")
    ingest.set_defaults(func=_cmd_ingest)

    find = sub.add_parser("find", help="search without the LLM")
    find.add_argument("query")
    find.add_argument("-k", type=int, default=5)
    find.set_defaults(func=_cmd_find)

    ask = sub.add_parser("ask", help="answer with citations")
    ask.add_argument("question")
    ask.add_argument("-k", type=int, default=6)
    ask.set_defaults(func=_cmd_ask)

    sub.add_parser("stats", help="show index stats").set_defaults(func=_cmd_stats)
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
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except KeyboardInterrupt:
        return 130
    except SystemExit as exc:
        if isinstance(exc.code, str):
            print(exc.code, file=sys.stderr)
            return 1
        raise


if __name__ == "__main__":
    raise SystemExit(main())
