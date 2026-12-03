<p align="center">
  <img src="web/public/icons/icon-192.png" width="84" alt="engram">
</p>

<h1 align="center">engram</h1>

<p align="center">
  <strong>Your notes stay markdown. Your memory gets a search engine.</strong><br>
  A local-first second brain with hybrid search, cited answers, a reader, and spaced review.
</p>

<p align="center">
  <a href="https://github.com/michaelatamuk/engram/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/michaelatamuk/engram/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-1f6feb">
  <img alt="385 Python, 31 Vitest, 14 Playwright tests" src="https://img.shields.io/badge/tests-385%20Python%20%2B%2031%20Vitest%20%2B%2014%20Playwright-2ea043">
  <img alt="PWA" src="https://img.shields.io/badge/PWA-offline%20shell-d97706">
  <img alt="MIT" src="https://img.shields.io/badge/license-MIT-2ea043">
</p>

<p align="center">
  <img src="docs/images/search.png" width="920" alt="engram search: hybrid results with sources">
</p>

---

## What it is

A folder of markdown is the source of truth. engram builds a **disposable
index** next to it, then gives you the things a folder cannot:

- **Find what you meant**, not only what you typed — exact words and meaning,
  fused into one ranked list.
- **Ask with citations** — every sentence points at the passages it came from.
- **Keep reading** — save a page, highlight it, turn the highlight into a note,
  and meet it again when it is due.
- **Own the data** — no cloud account, no proprietary database, no lock-in.
  Delete `data/` and rebuild.

```mermaid
flowchart LR
  V["vault/<br/>plain .md"] --> P["parse &amp; chunk"]
  P --> I[("SQLite<br/>FTS5 + vectors")]
  I --> R["hybrid retrieval<br/>+ optional rerank"]
  R --> A["answer<br/>with numbered sources"]
  I --> U["GUI · CLI · MCP<br/>reader · review"]
  A --> U
```

## 60-second start

From a checkout (the GitHub Release wheel and GHCR image are also available):

```bash
git clone https://github.com/michaelatamuk/engram.git
cd engram
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
engram doctor
engram serve
```

Open **http://127.0.0.1:7843**. The starter vault is enough to try the UI.
The first run creates `vault/`; `engram ingest` mirrors it into the index.

No model is required to start:

```bash
engram find "why we dropped Kafka"     # exact + keyword search, no model
engram add "a thought" --tag ops       # capture into inbox/
```

To get cited answers, point engram at any OpenAI-compatible endpoint:

```bash
export ENGRAM_LLM_BASE_URL=http://localhost:11434/v1
export ENGRAM_LLM_MODEL=qwen2.5:14b
engram ask "what did I decide about index storage?"
```

Or change it in **Settings → Answers** without touching the environment.

> **Why `doctor` first?** It checks Python, vault writability, index state,
> model compatibility and endpoint reachability. It is the fastest way to see
> which part of the setup is actually missing.

## The loop

```text
capture → find or ask → write → read → highlight → review → capture again
```

| Stage | What happens |
|---|---|
| **Capture** | Text, files, URLs, voice or the phone share sheet land in `inbox/` with front matter. |
| **Find** | FTS5 and vectors are fused with reciprocal rank fusion; `tag:`/`path:`/`after:` narrow the pool. |
| **Ask** | Retrieved passages are wrapped as untrusted data; the model must cite `[1]`, `[2]` or refuse. |
| **Write** | Every save is an atomic write with a SHA precondition, a revision snapshot and a reindex. |
| **Read** | A saved page keeps its extracted text; the reader has a 65-character measure and `j`/`k`. |
| **Review** | Highlights return on a 1, 3, 7, 21, 60-day schedule, one card at a time. |

### Search and answers

<p align="center">
  <img src="docs/images/search.png" width="820" alt="Hybrid search results">
</p>

- Instant search updates as you type; the URL is shareable.
- Sources open in a panel with the exact highlighted range.
- Answers stream token by token, cite their sources and offer **Check
  citations**.
- Results can be exported as a table of quoted fields, or saved as a note.
- Feedback on an answer becomes a candidate evaluation question.

### Read, highlight, remember

<p align="center">
  <img src="docs/images/reader.png" width="820" alt="Reader with highlights and review actions">
</p>

Save a URL from **Reading**. The page text is extracted once and lives in
`reading/` with its source, author and status, so the original can disappear.
Select text and press `h`; a highlight keeps its quote, offsets, optional
comment and — for PDFs — the page and normalised rectangles. After an edit it
re-anchors near its old offset; if the quote is gone it becomes **orphaned**
rather than deleted.

Highlights are ordinary searchable passages, export as a markdown quote, and
one click turns one into a linked note. The same highlight can join the review
queue. Miss a day? The queue is capped; it never turns into a debt dashboard.

<p align="center">
  <img src="docs/images/review.png" width="720" alt="Review card">
</p>

### Capture from anywhere

| Where | How |
|---|---|
| Browser | `Ctrl/Cmd+Shift+N` or `Alt+N`; drop files anywhere |
| Phone | PWA share target, or install the app |
| Telegram | Bot token in Settings → Privacy |
| Voice | Record in quick capture; STT goes to your endpoint |
| Files | Markdown, text, PDF; audio via `engram audio file.m4a` |
| URL | Paste it; private/loopback/metadata addresses are refused |

<p align="center">
  <img src="docs/images/home.png" width="820" alt="The digest: what to look at today">
</p>

### Notes that behave like files

- Wikilinks and backlinks; renaming rewrites inbound links.
- Revisions and restore; delete moves to `.engram-trash`, never unlinks.
- Typed properties (`status`, `priority`, `reviewed`, …) drive filters and
  sorting on the Notes page.
- A link graph and a per-note neighbourhood, capped for large vaults.
- “Open in Obsidian” when the vault already is an Obsidian vault.

### Offline, honestly

The PWA precaches the **shell** and keeps the last opened notes in IndexedDB.
Captures and edits made offline queue locally and flush on reconnect. A
conflict shows **pending / conflict / failed** with keep-mine, keep-theirs or
keep-both — never a silent overwrite. Search, answers and indexing still need
the server; the UI says so.

## Privacy is a feature

| Data | Where it goes |
|---|---|
| Notes, highlights, review history | Your disk (`vault/` + `data/`) |
| Search and embeddings | Local by default with `ENGRAM_EMBED=local`; otherwise your configured endpoint |
| Answers | Your configured OpenAI-compatible endpoint |
| URL capture | The URL you gave, with private ranges blocked on every redirect |
| Voice | Your configured STT endpoint |
| Telemetry | **None** |

The audit log stores model, purpose, token counts, latency and a prompt
**hash** — never the prompt or note text. Secrets are write-only in the UI and
masked in the API. See [`docs/privacy.md`](docs/privacy.md).

## Install

| Path | Command | Notes |
|---|---|---|
| Checkout (supported) | `pip install -e .` | Python 3.11+ |
| With local embeddings | `pip install -e ".[local]"` | `sentence-transformers`, fully offline |
| With PDF/HTML parsers | `pip install -e ".[parsers]"` | PyMuPDF + trafilatura |
| With MCP | `pip install -e ".[mcp]"` | `engram mcp` |
| GitHub Release wheel | `pip install engram-0.1.3-py3-none-any.whl` | Download from Releases |
| Container (pull) | `docker pull ghcr.io/michaelatamuk/engram:v0.1.3` | Multi-stage, non-root, healthcheck |
| Docker (build) | `docker build -f deploy/Dockerfile -t engram .` | Multi-stage, non-root, healthcheck |
| Render | `deploy/render.yaml` | Blueprint; tunnel is the better default |

Run behind TLS at a tunnel or reverse proxy. Set
`ENGRAM_ALLOWED_HOSTS=<public host>` and `ENGRAM_TOKEN` before exposing it.

## Configure

One registry drives the CLI, API and GUI. Precedence is
**defaults < `settings.toml` < environment**.

```bash
engram config list                 # human labels + technical names
engram config set answers.model llama3
engram config set search.results_per_page 10
engram config get privacy.link_graph
engram config export > settings.toml
```

The Settings page has **Simple** (ten everyday choices) and **Advanced**
(search, answers, indexing, memory, privacy, server, meaning). Everything has
a default, a reset, an impact preview and a “What does this mean?” disclosure.
Safe settings hot-reload; the rest show a restart banner.

## Backup and export

```bash
engram backup ~/engram-backup.zip            # vault + SHA-256 manifest
engram backup ~/engram-backup.zip --with-index
engram restore ~/engram-backup.zip --force   # verifies first, then rebuilds
engram export --vault ~/engram-vault.zip
engram export --note notes/atlas-search.md --html
engram export --digest
```

The same actions exist in Settings → Files and maintenance. A restore refuses a
non-empty vault unless you pass `--force`, and every checksum is verified before
a byte is written.

## CLI, compactly

```bash
engram ingest                 # reconcile the index with vault/
engram find "atlas"           # no model needed
engram ask "why atlas?"       # cited answer
engram add "..." --tag ops    # inbox/
engram digest [--write]       # what to look at today
engram related notes/a.md     # nearby notes with a reason
engram propose                # merge/link suggestions, never applied silently
engram backup / restore / export
engram readwise export.csv    # bring an existing library
engram audio meeting.m4a      # transcribe into the inbox
engram saved --add atlas --query "Atlas Search" --frequency daily
engram research               # run due saved searches
```

The examples use the demo vault in [`examples/vault/`](examples/vault/); copy it
to `vault/` or replace `atlas` with a term from your own notes.

The full command reference lives in [`docs/user-guide.md`](docs/user-guide.md).

## Docs

| | |
|---|---|
| [User guide](docs/user-guide.md) | install, capture, search, reading, backup |
| [Migrating to 0.2](docs/migration-0.2.md) | removed aliases and their replacements |
| [GUI](docs/gui.md) | routes, tokens, keyboard, plain-language dictionary, budgets |
| [Architecture](docs/architecture.md) | layers and the one-way dependency rule |
| [Retrieval](docs/retrieval.md) | fusion, filters, chunking, reranking |
| [Memory](docs/memory.md) | entities, salience, mentions and recall |
| [Agent memory](docs/agent-memory.md) | scopes, remember/recall/forget, approvals, M0-M9 |
| [Deployment](docs/deployment.md) | Docker, TLS, tunnel, Render |
| [Troubleshooting](docs/troubleshooting.md) | failures we actually reproduced |
| [Privacy](docs/privacy.md) | every egress flow, what is logged |
| [Evaluation](docs/eval.md) | deterministic CI gate and the manual real-embedder run |
| [Release](docs/release.md) | wheel/image flow and the cosign keyless steps |
| [ADRs](docs/decisions/) | the decisions behind the shape |
| [Roadmap](docs/roadmap.md) | 15 slices, 204 checkboxes — all closed |
| [Competitive gaps](docs/competitive-gaps.md) | competitor audit and the 0.3–1.0 plan |

## Develop

```bash
python -m unittest discover -s tests -t . -v   # 385 tests
lint-imports                                    # layer contracts
npm --prefix web run typecheck
npm --prefix web run lint                       # Biome
npm --prefix web run test                      # 31 Vitest
npm --prefix web run e2e                       # 14 Playwright: flow, PDF, axe, mobile
npm --prefix web run build                     # emits src/engram/interfaces/web/dist
engram eval --baseline eval/baseline.json      # recall@5 / MRR / nDCG@5 gate
```

The API publishes an OpenAPI 3.1 document at `GET /api/openapi.json` from the
Pydantic request and response models in `interfaces/web/`; the same models
validate the real responses in tests. FastAPI serves the document directly.
`python scripts/export_openapi.py && npm --prefix web run api:types` regenerates
`web/openapi.json` and the TypeScript definitions; CI fails if they drift.

CI runs ruff, mypy, `lint-imports`, Biome, the Python suite, Playwright e2e,
the web checks, CycloneDX SBOM generation, the wheel build and the size budget. The committed retrieval baseline uses the deterministic `hash`
embedder (recall@5 **0.860**); real-model numbers live separately in
`eval/questions.real.yaml` and never replace the gate.

## Status

**204 / 204 roadmap checkboxes closed.** `v0.2.0` is on `main`; [`v0.1.3`](https://github.com/michaelatamuk/engram/releases/tag/v0.1.3) is the last tagged release:
FastAPI transport, a validated Pydantic/OpenAPI contract, generated client
types, axe checks, durable SQLite jobs/undo, a visual PDF.js reader, a
single-worker runtime that keeps blocking work off the event loop, and a
domain-oriented `core`/`application`/`parse`/`providers`/`store`/`interfaces`
layout. Coverage is **81%**; the remaining polish is a real-model eval, not
missing plumbing.

Built with Python 3.11+, FastAPI, Uvicorn, SQLite (FTS5 + float32 vectors),
FastMCP, PDF.js, TypeScript, Vite, Preact and a lot of markdown.

## License

MIT. See [`LICENSE`](LICENSE).
