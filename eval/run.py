"""Retrieval quality harness: does the expected file land in the top-k?

Tests answer "did we break it". This answers "did it get better".
"""

from __future__ import annotations

import argparse
from pathlib import Path

import yaml

from engram import api, config
from engram.store import sqlite


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="engram-eval")
    parser.add_argument("path", nargs="?", default="eval/questions.yaml")
    parser.add_argument("-k", type=int, default=5)
    args = parser.parse_args(argv)

    questions = yaml.safe_load(Path(args.path).read_text(encoding="utf-8")) or []
    if not questions:
        print(f"no questions in {args.path}")
        return 1

    cfg = config.load()
    conn = sqlite.connect(cfg.db_path)

    passed = 0
    for item in questions:
        hits = api.search(conn, cfg, item["q"], k=args.k)
        paths = [hit["path"] for hit in hits]
        ok = item["expect"] in paths
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  {item['q']}")
        if not ok:
            print(f"      expected {item['expect']}, got {paths[:3]}")

    total = len(questions)
    print(f"\n{passed}/{total} top-{args.k} hit rate ({passed / total:.0%})")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
