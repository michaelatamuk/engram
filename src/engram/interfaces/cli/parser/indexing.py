"""Argparse wiring for indexing, search and evaluation."""

from __future__ import annotations

import argparse

from ..commands import index


def add_parsers(sub: argparse._SubParsersAction) -> None:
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
    sub.add_parser("reset", help="wipe the index").set_defaults(func=index._cmd_reset)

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
