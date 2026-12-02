# Retrieval

## Pipeline

1. **Parse** — markdown is native; PDF and HTML need optional extras.
2. **Chunk** — split on headings, then on size, keeping the section path.
3. **Embed** — one vector per chunk, L2-normalised.
4. **Index** — FTS5 row plus a float32 blob.
5. **Query** — embed the question and run BM25 on the same text.
6. **Fuse** — reciprocal rank fusion, no score calibration.
7. **Answer** — the model sees the top-k chunks and must cite them.

## Why hybrid

Vectors match meaning but drift on exact names, identifiers and code.
BM25 matches tokens but misses paraphrase. Fusing them is consistently
better than either, and RRF avoids the "how do I normalise two scores"
problem entirely.

## Chunking

Heading-aware, with the full section path prepended to every chunk
(`Deploy › Rollback`). A chunk that says only "run the script" is nearly
unretrievable; the same chunk prefixed with its path is not.

Knobs: `ENGRAM_CHUNK_SIZE` (1200), `ENGRAM_CHUNK_OVERLAP` (200).

## Tuning order

1. Fix the corpus: better headings beat any model.
2. Measure with `python eval/run.py`.
3. Raise `pool` before raising `k`.
4. Add a reranker over the top-40 only when the right chunk is in the pool
   but not in the top-5.

## Known limits

- Brute-force cosine is fine to ~50k chunks, then move to pgvector or Qdrant.
- `hash` embeddings exist for plumbing tests and retrieve by literal words.
- No semantic chunking; no query expansion; no reranker yet.
