"""Generate, list, accept and reject proposals."""

from __future__ import annotations

import json

from ..... import api, config
from ... import runtime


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
