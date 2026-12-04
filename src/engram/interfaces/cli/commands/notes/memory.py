"""Entity memory and the extracted entity catalogue."""

from __future__ import annotations

from pathlib import Path

from ..... import api, config
from ... import runtime


def _cmd_remember(args) -> int:
    cfg = config.load()
    text = " ".join(args.text).strip() if args.text else ""
    if not text:
        raise SystemExit("usage: engram remember \"a fact\"")
    result = api.remember_fact(
        cfg,
        text,
        key=args.key,
        subject=args.subject,
        remind=args.remind,
        expires=args.expires,
        revive=args.revive,
        scope=args.scope,
    )
    print(f"remembered {result['key']} at {result['path']}")
    return 0


def _cmd_recall(args) -> int:
    cfg = config.load()
    if args.stale:
        items = api.stale_facts(cfg, limit=args.limit)
    else:
        conn = runtime._connect(cfg)
        items = api.recall_facts(
            conn, cfg, args.query or "", limit=args.limit, scope=args.scope
        )
    if not items:
        print("nothing remembered")
        return 0
    for item in items:
        print(f"{item['key']}  {item['text'][:140]}")
        extra = f"  scope {item['scope']}"
        if item.get("remind"):
            extra += f"  remind {item['remind']}"
        if item.get("expires"):
            extra += f"  expires {item['expires']}"
        if item.get("confirmed"):
            extra += f"  strength {item['strength']:.2f}"
        print(f"  {item['path']}  {item['created'][:10]}{extra}")
    return 0


def _cmd_confirm(args) -> int:
    cfg = config.load()
    item = api.confirm_fact(cfg, args.key)
    print(
        f"confirmed {item['key']}  "
        f"{item['confirmations']} times  strength {item['strength']:.2f}"
    )
    return 0


def _cmd_forget(args) -> int:
    cfg = config.load()
    result = api.forget_fact(cfg, args.key, args.reason)
    print(f"forgot {args.key}: {result['trashed']}")
    return 0


def _cmd_why(args) -> int:
    cfg = config.load()
    result = api.why_fact(cfg, args.key)
    print(f"{result['key']}  subject {result['subject']}  {result['path']}")
    print(f"created {result['created']}  source {result['source']}")
    if result.get("valid_from"):
        print(f"valid_from {result['valid_from']}")
    if result.get("supersedes"):
        print(f"supersedes {result['supersedes'][:12]}")
    if result.get("remind"):
        print(f"remind {result['remind']}")
    if result.get("expires"):
        print(f"expires {result['expires']}")
    if result.get("forgotten"):
        print(f"forgotten {result['reason']}".rstrip())
    for revision in result["revisions"]:
        print(f"  revision {revision['sha'][:12]}  {revision['created']}")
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
