"""Argparse wiring for environment, watcher, Telegram, web and MCP."""

from __future__ import annotations

import argparse
import os

from ..commands import integrations


def add_parsers(sub: argparse._SubParsersAction) -> None:
    sub.add_parser("doctor", help="check the environment").set_defaults(
        func=integrations._cmd_doctor
    )

    ics = sub.add_parser(
        "ics", help="export due tasks and annual reminders as iCalendar"
    )
    ics.add_argument("--out", default=None, help="write to a file")
    ics.set_defaults(func=integrations._cmd_ics)

    notify = sub.add_parser(
        "notify", help="print or send due tasks and reminders"
    )
    notify.add_argument(
        "--send", action="store_true", help="send over Telegram"
    )
    notify.set_defaults(func=integrations._cmd_notify)

    email = sub.add_parser(
        "email", help="pull the newest messages from IMAP"
    )
    email.add_argument("--limit", type=int, default=None)
    email.set_defaults(func=integrations._cmd_email)

    git = sub.add_parser("git", help="vault git status and sync")
    actions = git.add_subparsers(dest="git_command")
    actions.add_parser("status", help="show branch, remote and changes")
    commit = actions.add_parser("commit", help="commit vault changes")
    commit.add_argument("--message", default="")
    actions.add_parser("pull", help="fast-forward from the remote")
    actions.add_parser("push", help="push commits")
    sync = actions.add_parser("sync", help="commit, pull and push")
    sync.add_argument("--message", default="")
    git.set_defaults(func=integrations._cmd_git)

    sub.add_parser(
        "weekly", help="write this week's review note"
    ).set_defaults(func=integrations._cmd_weekly)

    watch = sub.add_parser("watch", help="re-index when the vault changes")
    watch.add_argument("--interval", type=float, default=2.0)
    watch.add_argument("--once", action="store_true", help="poll once and exit")
    watch.set_defaults(func=integrations._cmd_watch)

    bot = sub.add_parser("telegram", help="capture messages from a Telegram bot")
    bot.add_argument("--token", default=None, help="defaults to ENGRAM_TELEGRAM_TOKEN")
    bot.add_argument("--once", action="store_true", help="poll once and exit")
    bot.set_defaults(func=integrations._cmd_telegram)

    contra = sub.add_parser(
        "contradictions", help="find conflicting notes about one entity"
    )
    contra.add_argument("--eval", default=None, help="score against a labelled file")
    contra.set_defaults(func=integrations._cmd_contradictions)

    feedback = sub.add_parser("feedback", help="useful answers as candidate eval questions")
    feedback.add_argument("--export", default=None, help="write a YAML question file")
    feedback.set_defaults(func=integrations._cmd_feedback)

    table = sub.add_parser("table", help="extract a table from search results")
    table.add_argument("query")
    table.add_argument("--columns", required=True, help="comma separated field names")
    table.add_argument("-k", type=int, default=5)
    table.add_argument("--format", choices=["md", "csv"], default="md")
    table.set_defaults(func=integrations._cmd_table)

    mcp = sub.add_parser("mcp", help="serve over MCP")
    mcp.add_argument(
        "--http",
        action="store_true",
        help="read-only HTTP/SSE transport for remote agents",
    )
    mcp.add_argument("--host", default="127.0.0.1")
    mcp.add_argument("--port", type=int, default=7867)
    mcp.set_defaults(func=integrations._cmd_mcp)

    mcp_sub = mcp.add_subparsers(dest="mcp_command")
    token = mcp_sub.add_parser("token", help="manage per-agent MCP tokens")
    token_sub = token.add_subparsers(dest="token_command")
    token_create = token_sub.add_parser("create", help="create a token")
    token_create.add_argument("--name", required=True)
    token_create.add_argument(
        "--scopes", default="read,propose", help="read or read,propose"
    )
    token_create.add_argument(
        "--fact-scopes",
        default="user",
        help="user, project:<id>, session:<id> or *",
    )
    token_create.set_defaults(func=integrations._cmd_mcp_token)
    token_list = token_sub.add_parser("list", help="list tokens")
    token_list.set_defaults(func=integrations._cmd_mcp_token)
    token_revoke = token_sub.add_parser("revoke", help="revoke a token")
    token_revoke.add_argument("--name", required=True)
    token_revoke.set_defaults(func=integrations._cmd_mcp_token)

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
    serve.set_defaults(func=integrations._cmd_serve)
