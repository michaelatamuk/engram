"""Capture a note and triage the untagged inbox."""

from __future__ import annotations

import sys
from pathlib import Path

from ..... import api, config


def _cmd_add(args) -> int:
    from .....parse import url as url_reader

    cfg = config.load()
    tags = tuple(tag.strip().lower() for tag in (args.tag or []) if tag.strip())

    if args.url:
        title, text = url_reader.fetch(args.url)
        source = args.url
    elif args.file:
        path = Path(args.file)
        title = None
        text = path.read_text(encoding="utf-8", errors="replace")
        source = f"file:{path.name}"
    elif args.text is not None:
        title, text, source = None, args.text, "text"
    else:
        title, text, source = None, sys.stdin.read(), "stdin"

    if args.title:
        title = args.title

    result = api.add_capture(
        cfg, text, source=source, tags=tags, title=title, index=not args.no_index
    )
    prefix = "already captured: " if result["duplicate"] else "captured: "
    print(prefix + result["path"])
    return 0


def _cmd_triage(_args) -> int:
    cfg = config.load()
    pending = api.triage(cfg)
    if not pending:
        print("inbox is clear")
        return 0
    for item in pending:
        created = item["created"][:10] or "—"
        print(f"{created:<10}  {item['path']}")
        print(f"            {item['title']}")
    print(f"\n{len(pending)} waiting for a tag")
    return 0
