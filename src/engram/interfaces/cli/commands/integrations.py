"""Commands that talk to other surfaces: watch, telegram, serve, mcp, doctor."""

from __future__ import annotations

from pathlib import Path

from .... import api, config
from ....core.errors import EngramError
from .. import runtime


def _cmd_watch(args) -> int:
    from ...watcher import run as watch

    return watch(config.load(), interval=args.interval, once=args.once)


def _cmd_telegram(args) -> int:
    from ...telegram import run as run_bot

    cfg = config.load()
    token = args.token or cfg.telegram_token
    if not token:
        raise EngramError("set ENGRAM_TELEGRAM_TOKEN or pass --token")
    return run_bot(cfg, token, once=args.once)


def _cmd_serve(args) -> int:
    from ...web.serve import serve

    serve(host=args.host, port=args.port, open_browser=args.open)
    return 0


def _cmd_mcp_token(args) -> int:
    cfg = config.load()
    command = getattr(args, "token_command", None)
    if command == "create":
        result = api.create_token(
            cfg, args.name, args.scopes, args.fact_scopes
        )
        print(
            f"created {result['name']} scopes {','.join(result['scopes'])} "
            f"facts {','.join(result['fact_scopes'])}"
        )
        print(result["token"])
        return 0
    if command == "revoke":
        result = api.revoke_token(cfg, args.name)
        print(f"revoked {result['revoked']}")
        return 0
    for item in api.list_tokens(cfg):
        state = "revoked" if item["revoked"] else "active"
        used = item["last_used"][:19] or "never"
        print(
            f"{item['name']}  {','.join(item['scopes'])}  "
            f"facts {','.join(item['fact_scopes'])}  {state}  "
            f"calls today {item['calls_today']}  uses {used}"
        )
    return 0


def _cmd_mcp(args) -> int:
    if getattr(args, "mcp_command", None) == "token":
        return _cmd_mcp_token(args)

    if getattr(args, "http", False):
        from ...mcp_http import serve_http

        serve_http(host=args.host, port=args.port)
        return 0

    from ...mcp import serve

    serve()
    return 0


def _cmd_ics(args) -> int:
    cfg = config.load()
    text = api.calendar_ics(runtime._connect(cfg), cfg)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text, end="")
    return 0


def _cmd_weekly(_args) -> int:
    cfg = config.load()
    result = api.weekly_review(cfg)
    print(
        f"wrote {result['path']}  {result['notes']} notes  "
        f"{result['tasks']} tasks"
    )
    return 0


def _cmd_git(args) -> int:
    cfg = config.load()
    action = args.git_command or "status"
    if action == "commit":
        result = api.git_commit(cfg, args.message)
        state = "committed" if result["committed"] else "nothing to commit"
        print(f"{state}: {result['message']}")
    elif action == "pull":
        print(api.git_pull(cfg)["output"] or "already up to date")
    elif action == "push":
        print(api.git_push(cfg)["output"] or "pushed")
    elif action == "sync":
        result = api.git_sync(cfg, args.message)
        print(f"committed: {result['committed']}")
        print(result["pull"] or "pull: up to date")
        print(result["push"] or "push: done")
    status = api.git_status(cfg)
    if not status["enabled"]:
        print("the vault is not a git repository")
        return 0
    print(
        f"branch {status['branch']}  remote {status['remote'] or '-'}  "
        f"ahead {status['ahead']}  behind {status['behind']}  "
        f"changed {len(status['changed'])}"
    )
    for path in status["changed"][:20]:
        print(f"  {path}")
    return 0


def _cmd_email(args) -> int:
    cfg = config.load()
    result = api.pull_email(cfg, args.limit)
    print(
        f"checked {result['checked']}  imported {result['imported']}  "
        f"skipped {result['skipped']}  meetings {result['meetings']}  "
        f"attachments {result['attachments']}"
    )
    return 0


def _cmd_notify(args) -> int:
    cfg = config.load()
    text = api.notify_text(runtime._connect(cfg), cfg)
    if not args.send:
        print(text)
        return 0

    from ...telegram import HttpTransport

    chat = cfg.telegram_chat.strip()
    if not cfg.telegram_token or not chat:
        raise EngramError(
            "set ENGRAM_TELEGRAM_TOKEN and ENGRAM_TELEGRAM_CHAT to send"
        )
    HttpTransport(cfg.telegram_token).send_message(chat, text)
    print("sent")
    return 0


def _cmd_doctor(_args) -> int:
    from ...doctor import FAIL, format_checks, run

    checks = run(config.load())
    for line in format_checks(checks):
        print(line)
    return 1 if any(check.status == FAIL for check in checks) else 0


def _cmd_contradictions(args) -> int:
    cfg = config.load()

    if args.eval:
        result = api.evaluate_contradictions(cfg, Path(args.eval))
        print(
            f"precision {result['precision']:.2f}  recall {result['recall']:.2f}  "
            f"over {result['cases']} cases"
        )
        return 0 if result["precision"] >= 0.8 else 1

    found = api.contradictions(runtime._connect(cfg), cfg)
    if not found:
        print("no contradictions found (this needs a model endpoint)")
        return 0

    for item in found:
        print(item["entity"])
        print(f"  A: {item['a']['path']}  {item['a']['snippet'][:100]}")
        print(f"  B: {item['b']['path']}  {item['b']['snippet'][:100]}")
    return 0


def _cmd_feedback(args) -> int:
    import yaml

    cfg = config.load()
    rows = api.feedback_questions(runtime._connect(cfg))
    if args.export:
        payload = [{"q": row["q"], "expect": row["expect"]} for row in rows]
        Path(args.export).write_text(
            yaml.safe_dump(payload, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        print(f"{len(payload)} questions written to {args.export}")
        return 0

    for row in rows:
        print(f"{row['q']}  ->  {row['expect']}")
    return 0


def _cmd_table(args) -> int:
    cfg = config.load()
    conn = runtime._connect(cfg)

    hits = api.search(conn, cfg, args.query, k=args.k)
    if not hits:
        print("nothing found")
        return 1

    columns = [part.strip() for part in args.columns.split(",") if part.strip()]
    result = api.extract_table(cfg, [hit["path"] for hit in hits], columns)

    if args.format == "csv":
        def cell(value: str) -> str:
            return '"' + str(value).replace('"', '""') + '"'

        print(",".join(cell(value) for value in ["path", *result["columns"]]))
        for row in result["rows"]:
            values = [row["path"], *[row["values"][column] for column in result["columns"]]]
            print(",".join(cell(value) for value in values))
        return 0

    print("| note | " + " | ".join(result["columns"]) + " |")
    print("| --- | " + " | ".join("---" for _ in result["columns"]) + " |")
    for row in result["rows"]:
        values = [row["path"], *[row["values"][column] for column in result["columns"]]]
        print("| " + " | ".join(str(value) for value in values) + " |")
    return 0
