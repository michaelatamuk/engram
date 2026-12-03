import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from engram import api, config
from engram.application.retrieval import evaluation
from engram.store import sqlite
from engram.store.sqlite import meta as meta_store

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "eval" / "corpus"
QUESTIONS = ROOT / "eval" / "questions.yaml"


class EvalTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.cfg = replace(
            config.load(home=self.root),
            vault=CORPUS,
            db_path=self.root / "data" / "index.db",
            embed_backend="hash",
            embed_dim=256,
            chunk_size=200,
            chunk_overlap=40,
        )
        self.conn = sqlite.connect(self.cfg.db_path)
        api.ingest(self.conn, self.cfg)

    def tearDown(self):
        self.conn.close()
        self._tmp.cleanup()

    def test_corpus_is_big_enough(self):
        self.assertGreaterEqual(len(list(CORPUS.glob("*.md"))), 30)
        self.assertGreaterEqual(meta_store.counts(self.conn)["chunks"], 300)

    def test_questions_cover_at_least_twenty_files(self):
        questions = evaluation.load_questions(QUESTIONS)
        self.assertEqual(len(questions), 50)
        self.assertGreaterEqual(len({question.expect for question in questions}), 20)

    def test_run_produces_ranks_and_a_summary(self):
        questions = evaluation.load_questions(QUESTIONS)
        results = evaluation.run(self.conn, self.cfg, questions, k=5)
        summary = evaluation.summarize(results, 5)

        self.assertEqual(len(results), len(questions))
        self.assertIn("recall@5", summary)
        # The hash stub is lexical: it must find some, not all.
        self.assertGreater(summary["recall@5"], 0.3)
        self.assertLessEqual(summary["recall@5"], 1.0)

    def test_baseline_meta_changes_are_detected(self):
        meta = evaluation.baseline_meta(self.cfg, CORPUS, pool=40, k=5)
        changed = evaluation.differences(meta, {**meta, "chunk_size": 999})
        self.assertEqual(len(changed), 1)
        self.assertIn("chunk_size", changed[0])

    def test_git_sha_is_provenance_not_a_condition(self):
        meta = evaluation.baseline_meta(self.cfg, CORPUS, pool=40, k=5)
        self.assertEqual(evaluation.differences(meta, {**meta, "git_sha": "other"}), [])

    def test_corpus_digest_is_stable(self):
        self.assertEqual(evaluation.corpus_digest(CORPUS), evaluation.corpus_digest(CORPUS))


if __name__ == "__main__":
    unittest.main()
