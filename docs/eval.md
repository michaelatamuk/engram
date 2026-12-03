# Evaluation

Two evaluations exist, and they intentionally never share numbers.

## CI gate (`eval/baseline.json`)

CI runs the deterministic `hash` embedder on `eval/corpus` and refuses a
recall@5 drop of more than two points. This is a plumbing gate: it catches
chunking, ranking and migration regressions without a network or a model.
`eval/questions.real.yaml` is not used here.

```bash
engram ingest --reset
engram eval --baseline eval/baseline.json
```

## Real embedder (`eval-real` workflow)

The `eval-real` workflow is manual (`workflow_dispatch`). It measures a real
embedding endpoint on the same corpus, so runs are comparable with each other
but are **not** a replacement for the CI baseline.

Required repository secrets:

| Secret | Meaning |
|---|---|
| `ENGRAM_EMBED_BASE_URL` | OpenAI-compatible embeddings endpoint |
| `ENGRAM_EMBED_API_KEY` | key for that endpoint |
| `ENGRAM_EMBED_MODEL` | model name, unless supplied as an input |

Inputs:

- `questions` — default `eval/questions.yaml`
- `corpus` — default `eval/corpus`
- `k` — retrieval depth, default `5`
- `model` — optional model override
- `dim` — embedding dimension; must match the model (default `1024`)

The workflow uploads `eval-real.json` (metrics plus per-question ranks). It does
not write a baseline and does not gate a merge.

## Your own vault

Point the same command at your vault and your own questions:

```bash
ENGRAM_EMBED=api \
ENGRAM_EMBED_BASE_URL=... \
ENGRAM_EMBED_API_KEY=... \
ENGRAM_EMBED_MODEL=... \
ENGRAM_EMBED_DIM=... \
ENGRAM_VAULT=/path/to/vault \
engram ingest --reset

ENGRAM_VAULT=/path/to/vault \
engram eval --questions eval/questions.real.yaml \
            --corpus /path/to/vault \
            --write-baseline eval/baseline.real.json
```

Fill `eval/questions.real.yaml` with ten questions you actually ask. `expect` is
the path of the note that must land in the top-k, relative to the corpus root.
A real baseline is only meaningful with the same model and dimension; record
both with the numbers.
