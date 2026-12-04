"""Revisions, restore and the trash."""

from __future__ import annotations

import os
from pathlib import Path

from ..... import api, config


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
    if str(args.path).lower().endswith((".zip", ".enc")):
        result = api.restore(
            cfg,
            Path(args.path),
            force=args.force,
            password=os.getenv("ENGRAM_BACKUP_PASSWORD"),
        )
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
