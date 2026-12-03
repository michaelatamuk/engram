"""Entity memory and the extracted entity catalogue."""

from __future__ import annotations

from pathlib import Path

from ..... import api, config
from ... import runtime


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
