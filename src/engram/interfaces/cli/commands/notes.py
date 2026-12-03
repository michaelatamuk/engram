"""Commands about individual notes: capture, triage, links, history, proposals."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from .... import api, config
from .. import runtime


def _cmd_add(args) -> int:
    from ....parse import url as url_reader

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


def _cmd_memory(args) -> int:
    cfg = config.load()
    record = api.memory(runtime._connect(cfg), cfg, args.entity)
    if record is None:
        print(f"nothing remembered about {args.entity!r}")
        return 1

    badge = " · pinned" if record["pinned"] else ""
    print(f"{record['name']} · salience {record['salience']:.2f}{badge}")
    for mention in record["mentions"]:
        when = (mention["created"] or "—")[:10]
        print(f"  {when}  {mention['path']}")
        print(f"            {mention['snippet'][:140]}")
    return 0


def _cmd_entities(args) -> int:
    cfg = config.load()
    conn = runtime._connect(cfg)

    if args.eval:
        result = api.evaluate_entities(cfg, Path(args.eval))
        print(
            f"precision {result['precision']:.2f}  recall {result['recall']:.2f}  "
            f"over {result['cases']} cases"
        )
        return 0 if result["precision"] >= 0.8 else 1

    if args.rebuild:
        result = api.rebuild_entities(conn, cfg)
        print(f"{result['entities']} entities, {result['mentions']} mentions")
        return 0

    rows = api.entities(conn, cfg, limit=args.limit)
    if not rows:
        print("no entities yet (run: engram entities --rebuild)")
        return 0
    for row in rows:
        mark = "*" if row["pinned"] else " "
        print(f"{mark} {row['salience']:>6.2f}  {row['name']}")
    return 0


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


def _cmd_history(args) -> int:
    cfg = config.load()
    rows = api.history(cfg, args.path)
    if not rows:
        print("no revisions yet")
        return 1
    for row in rows:
        print(f"{row['created']}  {row['sha'][:12]}")
    return 0


def _cmd_restore(args) -> int:
    cfg = config.load()
    if str(args.path).lower().endswith(".zip"):
        result = api.restore(cfg, Path(args.path), force=args.force)
        print(
            f"restored {result['restored']} files; "
            f"{result['chunks']} passages indexed"
        )
        return 0
    if args.revision:
        result = api.restore_revision(cfg, args.path, args.revision)
        print(f"restored {result['path']} at {args.revision[:12]}")
    else:
        result = api.undelete(cfg, args.path)
        print(f"restored {result['path']} from the trash")
    return 0


def _cmd_rm(args) -> int:
    cfg = config.load()
    result = api.delete_note(cfg, args.path)
    print(f"moved to trash: {result['trashed']}")
    return 0


def _cmd_trash(_args) -> int:
    names = api.trashed(config.load())
    if not names:
        print("trash is empty")
        return 0
    for name in names:
        print(name)
    return 0


def _cmd_propose(_args) -> int:
    cfg = config.load()
    result = api.propose(runtime._connect(cfg), cfg)
    print(f"{result['merges']} merge and {result['links']} link proposals")
    return 0


def _cmd_proposals(args) -> int:
    cfg = config.load()

    if args.accept is not None:
        result = api.accept_proposal(cfg, args.accept)
        print(f"accepted {result['kind']}: {result['result']}")
        return 0
    if args.reject is not None:
        api.reject_proposal(cfg, args.reject)
        print(f"rejected {args.reject}")
        return 0

    rows = api.proposals(runtime._connect(cfg))
    if not rows:
        print("no pending proposals (run: engram propose)")
        return 0

    for row in rows:
        payload = json.dumps(row["payload"], ensure_ascii=False)
        print(f"#{row['id']}  {row['kind']}  {payload}")
        for item in row["evidence"]:
            print(f"      {item}")
    return 0


def _cmd_properties(args) -> int:
    cfg = config.load()
    items = api.property_schema(cfg)
    if not items:
        print("no typed properties yet; define them in Settings or .engram/properties.json")
        return 0

    for item in items:
        scope = item["scope"] or "global"
        options = ", ".join(item["options"]) or "-"
        print(f"{item['name']:<14} {item['type']:<12} {scope:<12} {options}")
    return 0


def _cmd_notes(args) -> int:
    cfg = config.load()
    conn = runtime._connect(cfg)
    try:
        result = api.note_list(
            conn, cfg, api.parse_property_filters(args.where or ""), args.sort
        )
    finally:
        conn.close()

    for note in result["notes"]:
        values = "  ".join(
            f"{name}={value}" for name, value in sorted(note["values"].items())
        )
        print(f"{note['path']:<40} {values}")
    return 0
