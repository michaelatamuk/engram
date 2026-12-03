"""Command line: engram ingest | find | ask | stats | reset | serve | mcp."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .. import api, config, evaluation, log
from ..core.errors import EngramError
from ..store import sqlite
from ..version import version_string

ARROW = "\u203a"
DASH = "\u2014"


def _reconfigure_streams() -> None:
    """Windows consoles default to a legacy code page; never crash on output."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def _connect(cfg):
    return sqlite.connect(cfg.db_path)


def _cmd_ingest(args) -> int:
    cfg = config.load()
    conn = _connect(cfg)
    if args.reset:
        sqlite.reset(conn)
        print("index reset")

    counters = api.ingest(conn, cfg, full=args.full, reconcile=not args.no_reconcile)
    print(
        f"\n{counters['new']} new, {counters['updated']} updated, "
        f"{counters['unchanged']} unchanged, {counters['emptied']} emptied, "
        f"{counters['removed']} removed, {counters['renamed']} renamed, "
        f"{counters['chunks']} chunks indexed"
    )
    return 0


def _cmd_find(args) -> int:
    cfg = config.load()
    conn = _connect(cfg)

    if args.all:
        found = api.matches(conn, cfg, args.query)
        print(f"{found['total']} matches for {found['term']!r}")
        for row in found["files"]:
            print(f"{row['count']:>6}  {row['path']}")
        return 0 if found["total"] else 1

    hits = api.search(conn, cfg, args.query, k=args.k, explain=args.explain)
    if not hits:
        print("nothing found")
        return 1
    for hit in hits:
        heading = hit["heading"] or DASH
        print(f"{hit['cosine']:.3f}  {hit['path']} {ARROW} {heading}")
        if args.explain:
            print(
                f"       vector #{hit['vector_rank']}  bm25 #{hit['fts_rank']}  "
                f"rrf {hit['rrf']:.4f}"
            )
        print(f"       {hit['snippet'][:200]}\n")
    return 0


def _cmd_ask(args) -> int:
    cfg = config.load()
    result = api.answer(_connect(cfg), cfg, args.question, k=args.k)
    print(result["answer"])
    if result["sources"]:
        print("\nsources:")
        for source in result["sources"]:
            heading = source["heading"] or DASH
            print(f"  [{source['n']}] {source['path']} {ARROW} {heading}")
    return 0


def _cmd_add(args) -> int:
    from ..parse import url as url_reader

    cfg = config.load()
    tags = tuple(tag.strip().lower() for tag in (args.tag or []) if tag.strip())

    if args.url:
        title, text = url_reader.fetch(args.url)
        source = args.url
    elif args.file:
        path = Path(args.file)
        title = None
        text = path.read_text(encoding="utf-8", errors="replace")
        source = f"file:{path.name}"
    elif args.text is not None:
        title, text, source = None, args.text, "text"
    else:
        title, text, source = None, sys.stdin.read(), "stdin"

    if args.title:
        title = args.title

    result = api.add_capture(
        cfg, text, source=source, tags=tags, title=title, index=not args.no_index
    )
    prefix = "already captured: " if result["duplicate"] else "captured: "
    print(prefix + result["path"])
    return 0


def _cmd_triage(_args) -> int:
    cfg = config.load()
    pending = api.triage(cfg)
    if not pending:
        print("inbox is clear")
        return 0
    for item in pending:
        created = item["created"][:10] or "—"
        print(f"{created:<10}  {item['path']}")
        print(f"            {item['title']}")
    print(f"\n{len(pending)} waiting for a tag")
    return 0


def _cmd_watch(args) -> int:
    from .watcher import run as watch

    return watch(config.load(), interval=args.interval, once=args.once)


def _cmd_import(args) -> int:
    cfg = config.load()
    source = Path(args.path)
    if not source.exists():
        raise EngramError(f"path not found: {source}")

    if source.is_file() and source.suffix.lower() == ".enex":
        result = api.import_evernote(cfg, source)
        print(
            f"{result['imported']} imported, {result['duplicates']} duplicates, "
            f"{result['notes']} notes in the export"
        )
        return 0

    if not source.is_dir():
        raise EngramError(f"expected a folder or an .enex file: {source}")

    target = args.to or f"imported/{source.name}"
    result = api.import_folder(cfg, source, target)
    print(f"{result['imported']} imported, {result['skipped']} unchanged into {target}")
    return 0


def _cmd_telegram(args) -> int:
    from .telegram import run as run_bot

    cfg = config.load()
    token = args.token or cfg.telegram_token
    if not token:
        raise EngramError("set ENGRAM_TELEGRAM_TOKEN or pass --token")
    return run_bot(cfg, token, once=args.once)


def _cmd_memory(args) -> int:
    cfg = config.load()
    record = api.memory(_connect(cfg), cfg, args.entity)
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
    conn = _connect(cfg)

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


def _cmd_links(args) -> int:
    cfg = config.load()
    conn = _connect(cfg)

    if args.broken:
        rows = api.broken_links(conn, cfg)
        if not rows:
            print("no broken links")
            return 0
        for row in rows:
            print(f"{row['src']} -> {row['dst']}")
        return 0

    if args.for_path:
        rel = args.for_path
        print(rel)
        for row in api.backlinks(conn, rel):
            print(f"  <- {row['src']}")
        for row in api.outgoing(conn, rel):
            print(f"  -> {row['dst']}")
        return 0

    print("use --for PATH or --broken")
    return 0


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
    if str(args.path).lower().endswith(".zip"):
        result = api.restore(cfg, Path(args.path), force=args.force)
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


def _cmd_stats(_args) -> int:
    cfg = config.load()
    conn = _connect(cfg)
    data = api.stats(conn, cfg)
    print(f"vault     {data['vault']}")
    print(f"index     {data['index']}")
    print(f"embedder  {data['embedder']}")
    print(f"files     {data['files']}")
    print(f"chunks    {data['chunks']}")
    print(f"vectors   {data['vectors']}")
    return 0


def _cmd_reset(_args) -> int:
    sqlite.reset(_connect(config.load()))
    print("index reset; vault untouched")
    return 0


def _cmd_serve(args) -> int:
    from .web.server import serve

    serve(host=args.host, port=args.port, open_browser=args.open)
    return 0


def _cmd_mcp(_args) -> int:
    from .mcp.server import serve

    serve()
    return 0


def _cmd_doctor(_args) -> int:
    from .doctor import FAIL, run

    checks = run(config.load())
    width = max(len(check.name) for check in checks)
    for check in checks:
        print(f"{check.name:<{width}}  {check.status:<4}  {check.detail}")
    return 1 if any(check.status == FAIL for check in checks) else 0


def _cmd_eval(args) -> int:
    cfg = config.load()
    questions_path = Path(args.questions)
    if not questions_path.is_file():
        raise EngramError(f"questions not found: {questions_path}")

    questions = evaluation.load_questions(questions_path)
    if args.tag:
        questions = [item for item in questions if args.tag in item.tags]
    if not questions:
        raise EngramError(f"no questions tagged {args.tag!r}")

    results = evaluation.run(_connect(cfg), cfg, questions, k=args.k)
    summary = evaluation.summarize(results, args.k)

    if args.json:
        print(
            json.dumps(
                {
                    "metrics": summary,
                    "results": [
                        {
                            "q": result.question.text,
                            "expect": result.question.expect,
                            "rank": result.rank,
                        }
                        for result in results
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for result in results:
            hit = result.rank is not None and result.rank < args.k
            rank = "-" if result.rank is None else str(result.rank + 1)
            print(f"{'ok  ' if hit else 'miss'} {rank:>4}  {result.question.text}")
            if not hit:
                print(f"            expected {result.question.expect}, "
                      f"got {', '.join(result.ranked[:3]) or 'nothing'}")
        print()
        for name, value in summary.items():
            print(f"{name:<10} {value:.3f}")

    if args.write_baseline:
        meta = evaluation.baseline_meta(cfg, Path(args.corpus), args.pool, args.k)
        evaluation.save_baseline(Path(args.write_baseline), meta, summary, results)
        print(f"\nbaseline written to {args.write_baseline}")
        return 0

    if args.baseline:
        path = Path(args.baseline)
        if not path.is_file():
            raise EngramError(
                f"baseline not found: {path} (run with --write-baseline first)"
            )
        stored = evaluation.load_baseline(path)
        current_meta = evaluation.baseline_meta(cfg, Path(args.corpus), args.pool, args.k)
        changed = evaluation.differences(stored["meta"], current_meta)
        if changed:
            print("\ncannot compare: the conditions changed", file=sys.stderr)
            for line in changed:
                print(f"  {line}", file=sys.stderr)
            return 2

        key = f"recall@{args.k}"
        before = float(stored["metrics"][key])
        after = summary[key]
        print(f"\nbaseline {before:.3f} -> {after:.3f} ({after - before:+.3f})")
        if before - after > args.max_drop:
            print(
                f"regression of {before - after:.3f} exceeds {args.max_drop:.3f}",
                file=sys.stderr,
            )
            return 1

    return 0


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
    ingest.set_defaults(func=_cmd_ingest)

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
    find.set_defaults(func=_cmd_find)

    ask = sub.add_parser("ask", help="answer with citations")
    ask.add_argument("question")
    ask.add_argument("-k", type=int, default=6)
    ask.set_defaults(func=_cmd_ask)

    sub.add_parser("stats", help="show index stats").set_defaults(func=_cmd_stats)
    sub.add_parser("doctor", help="check the environment").set_defaults(func=_cmd_doctor)
    sub.add_parser("reset", help="wipe the index").set_defaults(func=_cmd_reset)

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
    add.set_defaults(func=_cmd_add)

    sub.add_parser("triage", help="list untagged inbox notes").set_defaults(
        func=_cmd_triage
    )

    watch = sub.add_parser("watch", help="re-index when the vault changes")
    watch.add_argument("--interval", type=float, default=2.0)
    watch.add_argument("--once", action="store_true", help="poll once and exit")
    watch.set_defaults(func=_cmd_watch)

    importer = sub.add_parser(
        "import", help="import a markdown folder or an .enex export"
    )
    importer.add_argument("path")
    importer.add_argument("--to", default=None, help="target folder inside the vault")
    importer.set_defaults(func=_cmd_import)

    bot = sub.add_parser("telegram", help="capture messages from a Telegram bot")
    bot.add_argument("--token", default=None, help="defaults to ENGRAM_TELEGRAM_TOKEN")
    bot.add_argument("--once", action="store_true", help="poll once and exit")
    bot.set_defaults(func=_cmd_telegram)

    memory = sub.add_parser("memory", help="what the base remembers about an entity")
    memory.add_argument("entity")
    memory.set_defaults(func=_cmd_memory)

    ent = sub.add_parser("entities", help="list, rebuild or score extracted entities")
    ent.add_argument("--rebuild", action="store_true")
    ent.add_argument("--eval", default=None, help="score against a labelled YAML file")
    ent.add_argument("--limit", type=int, default=50)
    ent.set_defaults(func=_cmd_entities)

    links = sub.add_parser("links", help="backlinks, outgoing links or broken ones")
    links.add_argument("--for", default=None, dest="for_path")
    links.add_argument("--broken", action="store_true")
    links.set_defaults(func=_cmd_links)

    hist = sub.add_parser("history", help="revisions of a note")
    hist.add_argument("path")
    hist.set_defaults(func=_cmd_history)

    restore = sub.add_parser("restore", help="restore a revision or a trashed note")
    restore.add_argument("path")
    restore.add_argument("--revision", default=None)
    restore.add_argument("--force", action="store_true")
    restore.set_defaults(func=_cmd_restore)

    rm = sub.add_parser("rm", help="move a note to .engram-trash")
    rm.add_argument("path")
    rm.set_defaults(func=_cmd_rm)

    sub.add_parser("trash", help="list trashed notes").set_defaults(func=_cmd_trash)

    sub.add_parser("propose", help="generate merge and link proposals").set_defaults(
        func=_cmd_propose
    )

    props = sub.add_parser("proposals", help="list, accept or reject proposals")
    props.add_argument("--accept", type=int, default=None)
    props.add_argument("--reject", type=int, default=None)
    props.set_defaults(func=_cmd_proposals)

    contra = sub.add_parser(
        "contradictions", help="find conflicting notes about one entity"
    )
    contra.add_argument("--eval", default=None, help="score against a labelled file")
    contra.set_defaults(func=_cmd_contradictions)

    feedback = sub.add_parser("feedback", help="useful answers as candidate eval questions")
    feedback.add_argument("--export", default=None, help="write a YAML question file")
    feedback.set_defaults(func=_cmd_feedback)

    table = sub.add_parser("table", help="extract a table from search results")
    table.add_argument("query")
    table.add_argument("--columns", required=True, help="comma separated field names")
    table.add_argument("-k", type=int, default=5)
    table.add_argument("--format", choices=["md", "csv"], default="md")
    table.set_defaults(func=_cmd_table)

    props = sub.add_parser("properties", help="list typed property definitions")
    props.set_defaults(func=_cmd_properties)

    notes = sub.add_parser("notes", help="list notes filtered by properties")
    notes.add_argument("--where", default="", help="e.g. status=active")
    notes.add_argument(
        "--sort",
        default="path",
        choices=["path", "-path", "modified", "-modified", "created", "-created"],
    )
    notes.set_defaults(func=_cmd_notes)

    config_cmd = sub.add_parser("config", help="read and change settings")
    actions = config_cmd.add_subparsers(dest="action", required=True)
    listing = actions.add_parser("list", help="show every setting")
    listing.add_argument("--advanced", action="store_true")
    listing.add_argument("--reveal", action="store_true")
    listing.set_defaults(func=_cmd_config)
    getter = actions.add_parser("get", help="show one setting")
    getter.add_argument("key")
    getter.add_argument("--reveal", action="store_true")
    getter.set_defaults(func=_cmd_config)
    setter = actions.add_parser("set", help="change one setting")
    setter.add_argument("key")
    setter.add_argument("value")
    setter.set_defaults(func=_cmd_config)
    unsetter = actions.add_parser("unset", help="return one setting to default")
    unsetter.add_argument("key")
    unsetter.set_defaults(func=_cmd_config)
    exporter = actions.add_parser("export", help="print or write a settings file")
    exporter.add_argument("--out", default=None)
    exporter.set_defaults(func=_cmd_config)
    importer = actions.add_parser("import", help="replace settings from a file")
    importer.add_argument("file")
    importer.set_defaults(func=_cmd_config)

    backup = sub.add_parser("backup", help="zip the vault with checksums")
    backup.add_argument("target", nargs="?", default="engram-backup.zip")
    backup.add_argument("--with-index", action="store_true")
    backup.set_defaults(func=_cmd_backup)
    export = sub.add_parser("export", help="export the vault, a note or a digest")
    export.add_argument("--vault", nargs="?", const="", default=None)
    export.add_argument("--note", default=None)
    export.add_argument("--digest", action="store_true")
    export.add_argument("--html", action="store_true")
    export.add_argument("--out", default=None)
    export.set_defaults(func=_cmd_export)

    readwise = sub.add_parser("readwise", help="import Readwise CSV or JSON")
    readwise.add_argument("file")
    readwise.set_defaults(func=_cmd_readwise)

    audio = sub.add_parser("audio", help="transcribe a recording into the inbox")
    audio.add_argument("file")
    audio.add_argument("--title", default=None)
    audio.add_argument("--tag", action="append", default=[])
    audio.set_defaults(func=_cmd_audio)

    dig = sub.add_parser("digest", help="what to look at today")
    dig.add_argument("--write", action="store_true", help="write notes/digest/<date>.md")
    dig.add_argument("--json", action="store_true")
    dig.add_argument(
        "--send", action="store_true", help="send to Telegram (needs env credentials)"
    )
    dig.set_defaults(func=_cmd_digest)

    rel = sub.add_parser("related", help="notes near this one")
    rel.add_argument("path")
    rel.add_argument("-k", type=int, default=5)
    rel.set_defaults(func=_cmd_related)

    saved = sub.add_parser("saved", help="saved searches")
    saved.add_argument("--add", default=None)
    saved.add_argument("--query", default=None)
    saved.add_argument("--remove", default=None)
    saved.add_argument(
        "--frequency", choices=["off", "daily", "weekly"], default="off"
    )
    saved.set_defaults(func=_cmd_saved)

    research = sub.add_parser("research", help="run scheduled saved searches")
    research.add_argument("--name", default=None)
    research.add_argument("--force", action="store_true")
    research.set_defaults(func=_cmd_research)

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
    evaluate.set_defaults(func=_cmd_eval)
    sub.add_parser("mcp", help="serve over MCP").set_defaults(func=_cmd_mcp)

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
    serve.set_defaults(func=_cmd_serve)

    return parser


def _cmd_propose(_args) -> int:
    cfg = config.load()
    result = api.propose(_connect(cfg), cfg)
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

    rows = api.proposals(_connect(cfg))
    if not rows:
        print("no pending proposals (run: engram propose)")
        return 0

    for row in rows:
        payload = json.dumps(row["payload"], ensure_ascii=False)
        print(f"#{row['id']}  {row['kind']}  {payload}")
        for item in row["evidence"]:
            print(f"      {item}")
    return 0


def _cmd_contradictions(args) -> int:
    cfg = config.load()

    if args.eval:
        result = api.evaluate_contradictions(cfg, Path(args.eval))
        print(
            f"precision {result['precision']:.2f}  recall {result['recall']:.2f}  "
            f"over {result['cases']} cases"
        )
        return 0 if result["precision"] >= 0.8 else 1

    found = api.contradictions(_connect(cfg), cfg)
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
    rows = api.feedback_questions(_connect(cfg))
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
    conn = _connect(cfg)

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


def _cmd_digest(args) -> int:
    cfg = config.load()
    conn = _connect(cfg)
    data = api.digest(conn, cfg)

    if args.send:
        from .telegram import HttpTransport

        chat = os.getenv("ENGRAM_TELEGRAM_CHAT")
        if not cfg.telegram_token or not chat:
            raise EngramError(
                "set ENGRAM_TELEGRAM_TOKEN and ENGRAM_TELEGRAM_CHAT to send the digest"
            )
        HttpTransport(cfg.telegram_token).send_message(int(chat), api.render_digest(data))
        print("digest sent to telegram")
        return 0

    if args.write:
        result = api.write_digest(cfg, data)
        print(f"wrote {result['path']}")
        return 0
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2, default=str))
        return 0

    print(api.render_digest(data), end="")
    return 0


def _cmd_related(args) -> int:
    cfg = config.load()
    rows = api.related(_connect(cfg), cfg, args.path, k=args.k)
    if not rows:
        print("nothing related yet")
        return 0
    for row in rows:
        print(f"{row['score']:.3f}  {row['path']}  ({row['reason']})")
    return 0


def _cmd_saved(args) -> int:
    cfg = config.load()

    if args.add:
        if not args.query:
            raise EngramError("--add needs --query")
        api.add_saved_search(cfg, args.add, args.query, args.frequency)
        print(f"saved search {args.add!r}")
        return 0

    if args.remove:
        result = api.remove_saved_search(cfg, args.remove)
        print(f"removed {result['removed']}")
        return 0

    rows = api.saved_searches(cfg)
    if not rows:
        print("no saved searches")
        return 0
    for row in rows:
        print(
            f"{row['name']}: {row['query']}"
            f"  [{row.get('frequency', 'off')}]"
        )
    return 0


def _cmd_research(args) -> int:
    cfg = config.load()
    written = api.run_research(cfg, args.name, force=args.force)
    if not written:
        print("no research due")
        return 0
    for item in written:
        print(f"{item['name']}: {item['path']} ({item['items']} new)")
    return 0


def main(argv: list[str] | None = None) -> int:
    _reconfigure_streams()
    args = build_parser().parse_args(argv)
    log.configure(verbose=getattr(args, "verbose", False))
    try:
        return args.func(args)
    except KeyboardInterrupt:
        return 130
    except EngramError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def _cmd_properties(args) -> int:
    cfg = config.load()
    items = api.property_schema(cfg)
    if not items:
        print("no typed properties yet; define them in Settings or .engram/properties.json")
        return 0

    for item in items:
        scope = item["scope"] or "global"
        options = ", ".join(item["options"]) or "-"
        print(f"{item['name']:<14} {item['type']:<12} {scope:<12} {options}")
    return 0


def _cmd_notes(args) -> int:
    cfg = config.load()
    conn = _connect(cfg)
    try:
        result = api.note_list(
            conn, cfg, api.parse_property_filters(args.where or ""), args.sort
        )
    finally:
        conn.close()

    for note in result["notes"]:
        values = "  ".join(
            f"{name}={value}" for name, value in sorted(note["values"].items())
        )
        print(f"{note['path']:<40} {values}")
    return 0


def _cmd_backup(args) -> int:
    cfg = config.load()
    result = api.backup(cfg, Path(args.target), with_index=args.with_index)
    print(f"{result['files']} files written to {result['archive']}")
    if result["index"]:
        print("the search data is included")
    return 0


def _cmd_export(args) -> int:
    cfg = config.load()
    if args.vault is not None:
        result = api.export_vault_bytes(cfg)
        target = Path(args.vault or args.out or result["filename"])
        target.write_bytes(result["data"])
        print(f"vault written to {target}")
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


def _cmd_audio(args) -> int:
    cfg = config.load()
    tags = tuple(tag.strip().lower() for tag in args.tag if tag.strip())
    result = api.import_audio(cfg, Path(args.file), args.title, tags)
    print(("already captured: " if result["duplicate"] else "captured: ") + result["path"])
    return 0


def _cmd_readwise(args) -> int:
    cfg = config.load()
    result = api.import_readwise(cfg, Path(args.file))
    print(
        f"{result['imported']} highlights imported, "
        f"{result['skipped']} skipped from {result['rows']} rows"
    )
    return 0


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


if __name__ == "__main__":
    raise SystemExit(main())
