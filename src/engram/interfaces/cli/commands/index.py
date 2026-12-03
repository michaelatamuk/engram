"""Commands that read or rebuild the index: ingest, find, ask, stats, eval."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from .... import api, config
from ....application.retrieval import evaluation
from ....core.errors import EngramError
from ....store.sqlite import meta as meta_store
from .. import runtime

ARROW = "\u203a"
DASH = "\u2014"


def _cmd_ingest(args) -> int:
    cfg = config.load()
    conn = runtime._connect(cfg)
    if args.reset:
        meta_store.reset(conn)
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
    conn = runtime._connect(cfg)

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
    result = api.answer(runtime._connect(cfg), cfg, args.question, k=args.k)
    print(result["answer"])
    if result["sources"]:
        print("\nsources:")
        for source in result["sources"]:
            heading = source["heading"] or DASH
            print(f"  [{source['n']}] {source['path']} {ARROW} {heading}")
    return 0


def _cmd_stats(_args) -> int:
    cfg = config.load()
    conn = runtime._connect(cfg)
    data = api.stats(conn, cfg)
    print(f"vault     {data['vault']}")
    print(f"index     {data['index']}")
    print(f"embedder  {data['embedder']}")
    print(f"files     {data['files']}")
    print(f"chunks    {data['chunks']}")
    print(f"vectors   {data['vectors']}")
    return 0


def _cmd_reset(_args) -> int:
    meta_store.reset(runtime._connect(config.load()))
    print("index reset; vault untouched")
    return 0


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

    results = evaluation.run(runtime._connect(cfg), cfg, questions, k=args.k)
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
