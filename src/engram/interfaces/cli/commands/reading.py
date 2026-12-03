"""Reading commands: import, readwise, audio, digest, related, saved, research."""

from __future__ import annotations

import json
import os
from pathlib import Path

from .... import api, config
from ....core.errors import EngramError
from .. import runtime


def _cmd_import(args) -> int:
    cfg = config.load()
    source = Path(args.path)
    if not source.exists():
        raise EngramError(f"path not found: {source}")

    if source.is_file() and source.suffix.lower() == ".enex":
        result = api.import_evernote(cfg, source)
        print(
            f"{result['imported']} imported, {result['duplicates']} duplicates, "
            f"{result['notes']} notes in the export"
        )
        return 0

    if source.is_file() and source.suffix.lower() == ".json":
        target = args.to or "inbox/roam"
        result = api.import_roam(cfg, source, target)
        print(
            f"{result['imported']} imported, {result['skipped']} skipped, "
            f"{result['unresolved_refs']} unresolved block refs, "
            f"{result['unresolved_links']} unresolved links into {target}"
        )
        return 0

    if source.is_file() and source.suffix.lower() in {".html", ".htm", ".zip"}:
        target = args.to or "inbox/apple"
        result = api.import_html_notes(cfg, source, target)
        print(
            f"{result['imported']} imported, {result['skipped']} skipped, "
            f"{result['attachments']} attachments into {target}"
        )
        return 0

    if not source.is_dir():
        raise EngramError(
            f"expected a folder, .enex, Roam JSON or HTML/zip: {source}"
        )

    target = args.to or f"imported/{source.name}"
    result = api.import_folder(cfg, source, target)
    print(f"{result['imported']} imported, {result['skipped']} unchanged into {target}")
    return 0


def _cmd_digest(args) -> int:
    cfg = config.load()
    conn = runtime._connect(cfg)
    data = api.digest(conn, cfg)

    if args.send:
        from ...telegram import HttpTransport

        chat = os.getenv("ENGRAM_TELEGRAM_CHAT")
        if not cfg.telegram_token or not chat:
            raise EngramError(
                "set ENGRAM_TELEGRAM_TOKEN and ENGRAM_TELEGRAM_CHAT to send the digest"
            )
        HttpTransport(cfg.telegram_token).send_message(int(chat), api.render_digest(data))
        print("digest sent to telegram")
        return 0

    if args.write:
        result = api.write_digest(cfg, data)
        print(f"wrote {result['path']}")
        return 0
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2, default=str))
        return 0

    print(api.render_digest(data), end="")
    return 0


def _cmd_related(args) -> int:
    cfg = config.load()
    rows = api.related(runtime._connect(cfg), cfg, args.path, k=args.k)
    if not rows:
        print("nothing related yet")
        return 0
    for row in rows:
        print(f"{row['score']:.3f}  {row['path']}  ({row['reason']})")
    return 0


def _cmd_saved(args) -> int:
    cfg = config.load()

    if args.add:
        if not args.query:
            raise EngramError("--add needs --query")
        api.add_saved_search(cfg, args.add, args.query, args.frequency)
        print(f"saved search {args.add!r}")
        return 0

    if args.remove:
        result = api.remove_saved_search(cfg, args.remove)
        print(f"removed {result['removed']}")
        return 0

    rows = api.saved_searches(cfg)
    if not rows:
        print("no saved searches")
        return 0
    for row in rows:
        print(
            f"{row['name']}: {row['query']}"
            f"  [{row.get('frequency', 'off')}]"
        )
    return 0


def _cmd_research(args) -> int:
    cfg = config.load()
    written = api.run_research(cfg, args.name, force=args.force)
    if not written:
        print("no research due")
        return 0
    for item in written:
        print(f"{item['name']}: {item['path']} ({item['items']} new)")
    return 0


def _cmd_audio(args) -> int:
    cfg = config.load()
    tags = tuple(tag.strip().lower() for tag in args.tag if tag.strip())
    result = api.import_audio(cfg, Path(args.file), args.title, tags)
    print(("already captured: " if result["duplicate"] else "captured: ") + result["path"])
    return 0


def _cmd_readwise(args) -> int:
    cfg = config.load()
    result = api.import_readwise(cfg, Path(args.file))
    print(
        f"{result['imported']} highlights imported, "
        f"{result['skipped']} skipped from {result['rows']} rows"
    )
    return 0
