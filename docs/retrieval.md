# Retrieval

## Pipeline

1. **Parse** — markdown is native; PDF and HTML need optional extras.
2. **Chunk** — split on headings, then on block boundaries; never inside a
   fenced code block; pack small blocks together.
3. **Embed** — one vector per chunk, L2-normalised.
4. **Index** — FTS5 row, float32 vector and a 64-bit simhash per chunk.
5. **Parse the query** — `path:`, `tag:`, `after:` and `before:` become
   filters; the rest is text.
6. **Rewrite** — alias expansion plus a stopword-stripped variant (rule based
   by default, a model behind `ENGRAM_REWRITE=llm`).
7. **Retrieve** — every variant runs through vectors and BM25; filters apply
   before each retriever's top-k.
8. **Fuse** — reciprocal rank fusion over all rankings.
9. **Dedupe** — near-identical passages collapse by simhash distance ≤ 3.
10. **Rerank** — optional, over the fused head.
11. **Answer** — the model sees numbered, delimited snippets and must cite.

## Implementation

`application/retrieval/search/` keeps the pipeline in three modules: `hybrid.py`
orchestrates `search()` and `_search()`; `stages.py` owns the vector cache,
candidate collection, RRF fusion and result shaping; and `literal.py` owns the
exhaustive `matches()` scan. The package `__init__.py` re-exports the same
names as before, so callers do not depend on the split.

## Measured quality

Corpus: 30 synthetic notes, 360 chunks; profile `hash`, 256 dimensions,
chunk 200 / overlap 40; 50 questions.

| Metric | Value |
|---|---|
| recall@5 | 0.920 |
| MRR | 0.871 |
| nDCG@5 | 0.883 |

Query variants and multi-query fusion moved recall@5 from 0.860 to 0.920.
This is a **lexical baseline on purpose**: `hash` embeddings cannot do
semantics, so the number leaves room for a real model and the CI gate can
actually fail. A real-model baseline is recorded separately from
`eval/questions.real.yaml`.

## Measured latency

`python scripts/bench.py --chunks 10000` on 4 cores, warm cache, hash
embeddings:

| Stage | p50 | p95 |
|---|---|---|
| embedding one query | 0.05 ms | 0.08 ms |
| full search | 55 ms | 63 ms |

Build of 10 000 chunks: 2.1 s. Budget is p95 < 150 ms excluding the network;
a real embedding endpoint adds its round trip and is measured separately.

The first benchmark run reported 215 ms p95. The cause was rebuilding a numpy
array from a list of rows on every query; the cache now stores the array
once.

## Why hybrid

Vectors match meaning but drift on exact names, identifiers and code. BM25
matches tokens but misses paraphrase. Fusing them is consistently better than
either, and RRF avoids the "how do I normalise two scores" problem entirely.

## Tuning order

1. Fix the corpus: better headings beat any model.
2. Measure with `engram eval --baseline eval/baseline.json`.
3. Raise `pool` before raising `k`.
4. Enable reranking (`ENGRAM_RERANK=llm`) only when the right chunk is in the
   pool but not in the top 5.
5. Add aliases for codenames and abbreviations before touching models.

## Known limits

- Brute-force cosine is fine to ~50k chunks; then move to pgvector or Qdrant.
- `hash` embeddings retrieve by literal words; they are a test fixture.
- No semantic chunking, no cross-encoder in the default path, no query
  expansion beyond aliases.
- Reranking adds one model call per search; it is off by default.
