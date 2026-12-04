"""Argparse wiring for captures and notes."""

from __future__ import annotations

import argparse

from ..commands import notes


def add_parsers(sub: argparse._SubParsersAction) -> None:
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

    memory = sub.add_parser("memory", help="what the base remembers about an entity")
    memory.add_argument("entity")
    memory.set_defaults(func=notes._cmd_memory)

    remember = sub.add_parser("remember", help="store a personal fact as memory")
    remember.add_argument("text", nargs="+")
    remember.add_argument("--key", default=None, help="stable key, derived by default")
    remember.add_argument("--subject", default="me")
    remember.add_argument(
        "--on", dest="remind", default=None, help="annual reminder as MM-DD"
    )
    remember.add_argument(
        "--expires", default=None, help="expiry as YYYY-MM-DD"
    )
    remember.add_argument(
        "--revive", action="store_true", help="recreate a forgotten fact"
    )
    remember.add_argument(
        "--scope", default=None, help="user, project:<id> or session:<id>"
    )
    remember.set_defaults(func=notes._cmd_remember)

    recall = sub.add_parser("recall", help="recall personal facts")
    recall.add_argument("query", nargs="?", default="")
    recall.add_argument("--limit", type=int, default=10)
    recall.add_argument("--scope", default="", help="filter by scope")
    recall.add_argument(
        "--stale", action="store_true", help="list facts that need a review"
    )
    recall.set_defaults(func=notes._cmd_recall)

    confirm = sub.add_parser("confirm", help="confirm a personal fact")
    confirm.add_argument("key")
    confirm.set_defaults(func=notes._cmd_confirm)

    forget = sub.add_parser("forget", help="move a personal fact to the trash")
    forget.add_argument("key")
    forget.add_argument("--reason", default="", help="why it was forgotten")
    forget.set_defaults(func=notes._cmd_forget)

    why = sub.add_parser("why", help="provenance for a personal fact")
    why.add_argument("key")
    why.set_defaults(func=notes._cmd_why)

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
