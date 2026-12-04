"""Configuration, backup and export commands."""

from __future__ import annotations

import getpass
import os
import sys
from pathlib import Path

from .... import api, config


def _setting_display(value, item: dict) -> str:
    if item["kind"] == "bool":
        return "on" if value in (True, "True", "true") else "off"
    if value is None or value == "":
        return "(not set)" if item["secret"] else "empty"
    if item["secret"] and value == "set":
        return "(set)"
    return str(value)


def _cmd_config(args) -> int:
    cfg = config.load()
    action = args.action

    if action in {"list", "get"}:
        items = api.settings_described(cfg, reveal=args.reveal)["settings"]
        if action == "get":
            items = [item for item in items if item["key"] == args.key]
            if not items:
                print(f"unknown setting: {args.key}", file=sys.stderr)
                return 1
        for item in items:
            if action == "list" and item["level"] == "advanced" and not args.advanced:
                continue
            value = item["value"]
            if item["secret"] and not item["is_set"]:
                value = "(not set)"
            elif item["secret"] and not args.reveal:
                value = "(set)"
            else:
                value = _setting_display(value, item)
            source = item["source"]
            locked = " locked" if item["locked"] else ""
            print(f"{item['label']} ({item['key']}) = {value}  [{source}{locked}]")
        return 0

    if action == "set":
        result = api.update_settings(cfg, {args.key: args.value}, surface="cli")
        if not result["changes"]:
            print("nothing changed")
        secrets = {
            item["key"]
            for item in api.settings_described(cfg)["settings"]
            if item["secret"]
        }
        for key, change in result["changes"].items():
            if key in secrets:
                print(f"{key}: changed")
            else:
                print(f"{key}: {change['from']} -> {change['to']}")
        return 0

    if action == "unset":
        result = api.reset_setting(cfg, args.key, surface="cli")
        print(f"{args.key}: {'returned to default' if result['removed'] else 'already default'}")
        return 0

    if action == "export":
        text = api.export_settings(cfg)["text"]
        if args.out:
            Path(args.out).write_text(text, encoding="utf-8")
            print(f"settings written to {args.out}")
        else:
            print(text, end="")
        return 0

    if action == "import":
        text = Path(args.file).read_text(encoding="utf-8")
        result = api.import_settings(cfg, text, surface="cli")
        print(f"{len(result['changes'])} settings changed")
        return 0

    return 1


def _backup_password() -> str:
    value = os.getenv("ENGRAM_BACKUP_PASSWORD")
    if value:
        return value
    if sys.stdin.isatty():
        return getpass.getpass("Backup password: ")
    raise SystemExit("set ENGRAM_BACKUP_PASSWORD for an encrypted backup")


def _cmd_backup(args) -> int:
    cfg = config.load()
    password = _backup_password() if args.encrypt else None
    result = api.backup(
        cfg,
        Path(args.target),
        with_index=args.with_index,
        password=password,
    )
    print(f"{result['files']} files written to {result['archive']}")
    if result["index"]:
        print("the search data is included")
    if result["encrypted"]:
        print("the archive is encrypted")
    return 0


def _cmd_export(args) -> int:
    cfg = config.load()
    if args.vault is not None:
        result = api.export_vault_bytes(cfg)
        target = Path(args.vault or args.out or result["filename"])
        target.write_bytes(result["data"])
        print(f"vault written to {target}")
        return 0
    if args.site:
        result = api.export_site_bytes(cfg)
        target = Path(args.out or result["filename"])
        target.write_bytes(result["data"])
        print(f"site written to {target}")
        return 0
    if args.note:
        result = api.export_note(cfg, args.note, as_html=args.html)
    elif args.digest:
        result = api.export_digest(cfg)
    else:
        print("use --vault, --note PATH or --digest", file=sys.stderr)
        return 1

    if args.out:
        Path(args.out).write_text(result["text"], encoding="utf-8")
        print(f"written to {args.out}")
    else:
        print(result["text"], end="")
    return 0
