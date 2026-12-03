"""The ``argparse`` surface: every subcommand and its flags."""

from __future__ import annotations

import argparse
import os

from ...version import version_string
from .commands import index, integrations, notes, reading, settings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="engram", description="Personal second brain: markdown in, cited answers out."
    )
    parser.add_argument("--version", action="version", version=version_string())
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="log what happens to stderr"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest", help="index the vault")
    ingest.add_argument("--full", action="store_true", help="re-chunk every file")
    ingest.add_argument("--reset", action="store_true", help="wipe the index first")
    ingest.add_argument(
        "--no-reconcile",
        action="store_true",
        help="keep index entries whose files no longer exist in the vault",
    )
    ingest.set_defaults(func=index._cmd_ingest)

    find = sub.add_parser("find", help="search without the model")
    find.add_argument("query")
    find.add_argument("-k", type=int, default=5)
    find.add_argument(
        "--explain", action="store_true", help="show vector and keyword ranks"
    )
    find.add_argument(
        "--all",
        action="store_true",
        help="exhaustive literal search: every occurrence with a count",
    )
    find.set_defaults(func=index._cmd_find)

    ask = sub.add_parser("ask", help="answer with citations")
    ask.add_argument("question")
    ask.add_argument("-k", type=int, default=6)
    ask.set_defaults(func=index._cmd_ask)

    sub.add_parser("stats", help="show index stats").set_defaults(func=index._cmd_stats)
    sub.add_parser("doctor", help="check the environment").set_defaults(
        func=integrations._cmd_doctor
    )
    sub.add_parser("reset", help="wipe the index").set_defaults(func=index._cmd_reset)

    add = sub.add_parser("add", help="capture text, a file or a URL")
    add.add_argument("text", nargs="?", help="text to capture (default: stdin)")
    add.add_argument("--file", help="read the capture from a file")
    add.add_argument("--url", help="fetch a page and capture its text")
    add.add_argument("--title", help="override the generated title")
    add.add_argument("--tag", action="append", default=[], help="repeatable")
    add.add_argument(
        "--no-index", action="store_true", dest="no_index",
        help="write the note but do not index it yet",
    )
    add.set_defaults(func=notes._cmd_add)

    sub.add_parser("triage", help="list untagged inbox notes").set_defaults(
        func=notes._cmd_triage
    )

    watch = sub.add_parser("watch", help="re-index when the vault changes")
    watch.add_argument("--interval", type=float, default=2.0)
    watch.add_argument("--once", action="store_true", help="poll once and exit")
    watch.set_defaults(func=integrations._cmd_watch)

    importer = sub.add_parser(
        "import", help="import a markdown folder or an .enex export"
    )
    importer.add_argument("path")
    importer.add_argument("--to", default=None, help="target folder inside the vault")
    importer.set_defaults(func=reading._cmd_import)

    bot = sub.add_parser("telegram", help="capture messages from a Telegram bot")
    bot.add_argument("--token", default=None, help="defaults to ENGRAM_TELEGRAM_TOKEN")
    bot.add_argument("--once", action="store_true", help="poll once and exit")
    bot.set_defaults(func=integrations._cmd_telegram)

    memory = sub.add_parser("memory", help="what the base remembers about an entity")
    memory.add_argument("entity")
    memory.set_defaults(func=notes._cmd_memory)

    ent = sub.add_parser("entities", help="list, rebuild or score extracted entities")
    ent.add_argument("--rebuild", action="store_true")
    ent.add_argument("--eval", default=None, help="score against a labelled YAML file")
    ent.add_argument("--limit", type=int, default=50)
    ent.set_defaults(func=notes._cmd_entities)

    links = sub.add_parser("links", help="backlinks, outgoing links or broken ones")
    links.add_argument("--for", default=None, dest="for_path")
    links.add_argument("--broken", action="store_true")
    links.set_defaults(func=notes._cmd_links)

    hist = sub.add_parser("history", help="revisions of a note")
    hist.add_argument("path")
    hist.set_defaults(func=notes._cmd_history)

    restore = sub.add_parser("restore", help="restore a revision or a trashed note")
    restore.add_argument("path")
    restore.add_argument("--revision", default=None)
    restore.add_argument("--force", action="store_true")
    restore.set_defaults(func=notes._cmd_restore)

    rm = sub.add_parser("rm", help="move a note to .engram-trash")
    rm.add_argument("path")
    rm.set_defaults(func=notes._cmd_rm)

    sub.add_parser("trash", help="list trashed notes").set_defaults(
        func=notes._cmd_trash
    )

    sub.add_parser("propose", help="generate merge and link proposals").set_defaults(
        func=notes._cmd_propose
    )

    props = sub.add_parser("proposals", help="list, accept or reject proposals")
    props.add_argument("--accept", type=int, default=None)
    props.add_argument("--reject", type=int, default=None)
    props.set_defaults(func=notes._cmd_proposals)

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

    props = sub.add_parser("properties", help="list typed property definitions")
    props.set_defaults(func=notes._cmd_properties)

    notes_cmd = sub.add_parser("notes", help="list notes filtered by properties")
    notes_cmd.add_argument("--where", default="", help="e.g. status=active")
    notes_cmd.add_argument(
        "--sort",
        default="path",
        choices=["path", "-path", "modified", "-modified", "created", "-created"],
    )
    notes_cmd.set_defaults(func=notes._cmd_notes)

    config_cmd = sub.add_parser("config", help="read and change settings")
    actions = config_cmd.add_subparsers(dest="action", required=True)
    listing = actions.add_parser("list", help="show every setting")
    listing.add_argument("--advanced", action="store_true")
    listing.add_argument("--reveal", action="store_true")
    listing.set_defaults(func=settings._cmd_config)
    getter = actions.add_parser("get", help="show one setting")
    getter.add_argument("key")
    getter.add_argument("--reveal", action="store_true")
    getter.set_defaults(func=settings._cmd_config)
    setter = actions.add_parser("set", help="change one setting")
    setter.add_argument("key")
    setter.add_argument("value")
    setter.set_defaults(func=settings._cmd_config)
    unsetter = actions.add_parser("unset", help="return one setting to default")
    unsetter.add_argument("key")
    unsetter.set_defaults(func=settings._cmd_config)
    exporter = actions.add_parser("export", help="print or write a settings file")
    exporter.add_argument("--out", default=None)
    exporter.set_defaults(func=settings._cmd_config)
    importer = actions.add_parser("import", help="replace settings from a file")
    importer.add_argument("file")
    importer.set_defaults(func=settings._cmd_config)

    backup = sub.add_parser("backup", help="zip the vault with checksums")
    backup.add_argument("target", nargs="?", default="engram-backup.zip")
    backup.add_argument("--with-index", action="store_true")
    backup.set_defaults(func=settings._cmd_backup)
    export = sub.add_parser("export", help="export the vault, a note or a digest")
    export.add_argument("--vault", nargs="?", const="", default=None)
    export.add_argument("--note", default=None)
    export.add_argument("--digest", action="store_true")
    export.add_argument("--html", action="store_true")
    export.add_argument("--out", default=None)
    export.set_defaults(func=settings._cmd_export)

    readwise = sub.add_parser("readwise", help="import Readwise CSV or JSON")
    readwise.add_argument("file")
    readwise.set_defaults(func=reading._cmd_readwise)

    audio = sub.add_parser("audio", help="transcribe a recording into the inbox")
    audio.add_argument("file")
    audio.add_argument("--title", default=None)
    audio.add_argument("--tag", action="append", default=[])
    audio.set_defaults(func=reading._cmd_audio)

    dig = sub.add_parser("digest", help="what to look at today")
    dig.add_argument("--write", action="store_true", help="write notes/digest/<date>.md")
    dig.add_argument("--json", action="store_true")
    dig.add_argument(
        "--send", action="store_true", help="send to Telegram (needs env credentials)"
    )
    dig.set_defaults(func=reading._cmd_digest)

    rel = sub.add_parser("related", help="notes near this one")
    rel.add_argument("path")
    rel.add_argument("-k", type=int, default=5)
    rel.set_defaults(func=reading._cmd_related)

    saved = sub.add_parser("saved", help="saved searches")
    saved.add_argument("--add", default=None)
    saved.add_argument("--query", default=None)
    saved.add_argument("--remove", default=None)
    saved.add_argument(
        "--frequency", choices=["off", "daily", "weekly"], default="off"
    )
    saved.set_defaults(func=reading._cmd_saved)

    research = sub.add_parser("research", help="run scheduled saved searches")
    research.add_argument("--name", default=None)
    research.add_argument("--force", action="store_true")
    research.set_defaults(func=reading._cmd_research)

    evaluate = sub.add_parser("eval", help="measure retrieval quality")
    evaluate.add_argument("--questions", default="eval/questions.yaml")
    evaluate.add_argument("--corpus", default="eval/corpus")
    evaluate.add_argument("--baseline", default=None)
    evaluate.add_argument("--write-baseline", default=None, dest="write_baseline")
    evaluate.add_argument("-k", type=int, default=5)
    evaluate.add_argument("--pool", type=int, default=40)
    evaluate.add_argument("--tag", default=None)
    evaluate.add_argument("--json", action="store_true")
    evaluate.add_argument("--max-drop", type=float, default=0.02, dest="max_drop")
    evaluate.set_defaults(func=index._cmd_eval)
    sub.add_parser("mcp", help="serve over MCP").set_defaults(
        func=integrations._cmd_mcp
    )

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

    return parser
