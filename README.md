# engram

A personal knowledge base: markdown lives in a folder, and on top of it —
hybrid search and cited answers.

**Core principle:** knowledge is `.md` files in `vault/`. The index in `data/`
is derived: delete it and rebuild at any time. Nothing important lives only
in the database.

```
vault/          <- source of truth, written by you (git init here)
data/index.db   <- index: FTS5 + vectors, disposable
engram/         <- the code
mcp_server.py   <- MCP wrapper for any client
```

## Quick start

```bash
pip install -e .                  # numpy + openai; the rest is optional
engram ingest                     # index vault/
engram find "why we dropped Kafka"
engram ask  "what did I decide about index storage?"
```

Without installing the package, straight from this folder:

```bash
py -m engram.cli ingest
py -m engram.cli find "Kafka"
```

## Models

Everything is configured through environment variables — see `engram/config.py`.

| Variable | Default | Meaning |
|---|---|---|
| `ENGRAM_VAULT` | `./vault` | folder with the knowledge |
| `ENGRAM_DB` | `./data/index.db` | index file |
| `ENGRAM_EMBED` | `api` | `api` / `local` / `hash` |
| `ENGRAM_EMBED_MODEL` | `bge-m3` | embedding model name |
| `ENGRAM_EMBED_BASE_URL` | `http://localhost:11434/v1` | OpenAI-compatible endpoint |
| `ENGRAM_LLM_MODEL` | `qwen2.5:14b` | model used for answers |

Three embedding backends:

- **api** — any OpenAI-compatible server: Ollama, vLLM, OpenAI. Nothing heavy locally.
- **local** — `sentence-transformers`, fully offline (`pip install -e .[local]`).
- **hash** — no model, no network; only to check that the pipeline is wired up.
  Retrieval degrades to literal word overlap, nothing more.

Switching models requires a rebuild: `engram ingest --reset`.

## PDF and HTML

Optional:

```bash
pip install -e .[parsers]     # pymupdf + trafilatura
```

Without them, PDF and HTML files are skipped with a warning; markdown always works.

## Web UI

```bash
engram serve              # http://127.0.0.1:7843
engram serve --port 0     # any free port
```

One page: search, cited answers (the `Ask` button needs a model endpoint),
and clicking a result expands the full chunk. If the port is taken, the
server picks a free one and prints the real address; override with `--port`
or `ENGRAM_PORT`. Bound to 127.0.0.1 only.

**This UI has no authentication by default.** It exposes every note in the
vault. Do not bind it to a public address without setting `ENGRAM_TOKEN`:

```bash
ENGRAM_TOKEN="long-random-string" engram serve --host 0.0.0.0
```

Then HTTP Basic auth applies: any username, the token as the password.
Browsers prompt for it automatically.

## Deploy

`Dockerfile` builds a self-contained image; the index is rebuilt at boot
from the baked-in vault, so no persistent disk is needed.

```bash
docker build -t engram .
docker run -p 8080:8080 -e ENGRAM_TOKEN=secret engram
```

`render.yaml` is a one-click Render blueprint. Any container host works:
set `PORT`, and set `ENGRAM_TOKEN` unless the instance is private.

The deployed copy serves whatever is in `vault/` at build time. That vault
is committed to this repo — if the repo ever goes public, move personal
notes out first.

## MCP

```bash
engram mcp
```

or connect a client directly:

```json
{"mcpServers": {"engram": {"command": "python",
  "args": ["C:/Workspace/openjiuwenothers/engram/mcp_server.py"]}}}
```

Tools: `search_notes`, `ask_notes`, `read_note`, `write_note`.

## How retrieval works

1. Query -> embedding -> cosine over every vector (top-40).
2. The same query -> FTS5/BM25 (top-40).
3. Fuse with reciprocal rank fusion — no score calibration needed.
4. The answer is built only from the retrieved snippets, with source numbers.

The hybrid exists because vectors miss exact names and code, while BM25
misses paraphrase. Either one alone is worse.

## Next

- `eval/questions.yaml` — real questions with the expected file; measure
  top-5 hit rate after every change.
- A Telegram bot for capturing thoughts on the go.
- A reranker (bge-reranker) over the top-40 once quality plateaus.
- pgvector instead of brute force once the vault passes ~50k chunks.
