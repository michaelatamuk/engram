<p align="center">
  <img src="web/public/icons/icon-192.png" width="84" alt="engram">
</p>

<h1 align="center">engram</h1>

<p align="center">
  <strong>Your notes stay markdown. Your memory gets a search engine.</strong><br>
  A local-first second brain with hybrid search, cited answers, daily notes, a reader and spaced review.
</p>

<p align="center">
  <a href="https://github.com/michaelatamuk/engram/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/michaelatamuk/engram/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-1f6feb">
  <img alt="PWA" src="https://img.shields.io/badge/PWA-offline%20shell-d97706">
  <img alt="MIT" src="https://img.shields.io/badge/license-MIT-2ea043">
</p>

<p align="center"><sub>0.2 complete · 0.3 capture in development</sub></p>

<p align="center">
  <img src="docs/images/home.png" width="920" alt="engram digest: what to look at today">
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#what-you-get">What you get</a> ·
  <a href="#is-engram-for-you">Is it for you?</a> ·
  <a href="#privacy">Privacy</a> ·
  <a href="#docs">Docs</a>
</p>

---

## What it is

A folder of markdown is the source of truth. engram builds a **disposable
index** next to it, then gives you the things a folder cannot:

- **Find what you meant**, not only what you typed — exact words and meaning,
  fused into one ranked list.
- **Ask with citations** — every answer points at the passages it came from.
- **Keep reading** — save a page, highlight it, turn the highlight into a note,
  and meet it again when it is due.
- **Write in the open** — notes, wikilinks and typed properties over ordinary
  markdown, with table, board and calendar views on top.
- **Own the data** — no cloud account, no proprietary database, no lock-in.
  Delete `data/` and rebuild.

```mermaid
flowchart LR
  V["vault/<br/>plain .md"] --> P["parse &amp; chunk"]
  P --> I[("SQLite<br/>FTS5 + vectors")]
  I --> R["hybrid retrieval<br/>+ optional rerank"]
  R --> A["answer<br/>with numbered sources"]
  I --> U["GUI · CLI · MCP<br/>reader · review · daily"]
  A --> U
```

## Quick start

### From source

```bash
git clone https://github.com/michaelatamuk/engram.git
cd engram
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
```

Then choose how meaning is compared and keep that choice for both commands:

```bash
# No embedding service yet: deterministic hash search, no network.
export ENGRAM_EMBED=hash

# Or semantic search through an OpenAI-compatible endpoint (Ollama by default).
# ollama pull bge-m3
# export ENGRAM_EMBED=api

engram doctor
engram ingest
engram serve
```

Open **http://127.0.0.1:7843**. The first run creates `vault/`; the starter
vault is enough to try the UI.

Want the exact `atlas` demo from the screenshots? Copy
[`examples/vault/`](examples/vault/) over `vault/` (or point `ENGRAM_VAULT` at
it) and run `engram ingest`. Otherwise use a term from your own notes.

On Windows PowerShell the same choice looks like:

```powershell
$env:ENGRAM_EMBED = "hash"
engram doctor
engram ingest
engram serve
```

> The index records the embedder. Using `hash` for `ingest` and `api` for
> `serve` produces a mismatch and an empty search; set `ENGRAM_EMBED` once in
> the environment or in `settings.toml` and keep it stable.

### With uv

```bash
uv venv
uv pip install -e .
export ENGRAM_EMBED=hash   # or api; keep it for ingest and serve
uv run engram doctor
uv run engram ingest
uv run engram serve
```

### With Docker

```bash
docker build -f deploy/Dockerfile -t engram .
docker run --rm -p 8080:8080 -e ENGRAM_TOKEN=secret engram
```

The image ships the demo vault, runs as a non-root user and rebuilds the index
at boot. For a personal vault, mount it and read
[Deployment](docs/deployment.md) first.

### No model needed to start

Search works without an LLM. Answers need one, but any OpenAI-compatible
endpoint will do:

```bash
# Choose one endpoint.

# Ollama, local
export ENGRAM_LLM_BASE_URL=http://localhost:11434/v1
export ENGRAM_LLM_MODEL=qwen2.5:14b
export ENGRAM_LLM_API_KEY=ollama

# DeepSeek
export ENGRAM_LLM_BASE_URL=https://api.deepseek.com
export ENGRAM_LLM_MODEL=deepseek-chat
export ENGRAM_LLM_API_KEY=sk-...

engram ask "what did I decide about index storage?"
```

Or change it in **Settings → Answers** without touching the environment.
Changing the chat model does not re-index anything. Changing the embedding
model does: run `engram ingest --reset`.

## What you get

| Area | What it does |
|---|---|
| **Capture** | Browser hotkey and bookmarklet, phone share target, Telegram, voice, files, URLs. Offline captures queue and flush on reconnect. |
| **Find** | FTS5 and vectors fused with reciprocal rank fusion; `tag:`/`path:`/`after:` filters; results grouped by note with rank explanations. |
| **Ask** | Streaming answers with numbered sources, a citation check and feedback that becomes a candidate evaluation question. |
| **Write** | Notes, wikilinks and backlinks, typed properties, table/board/calendar layouts, saved views, revisions and trash. |
| **Read** | A reader for articles and PDFs, highlights with offsets and page rectangles, highlight-to-note, re-anchoring after edits. |
| **Review** | Highlights return on a 1, 3, 7, 21, 60-day schedule, one card at a time and capped. |
| **Daily** | Today's note, templates, date navigation and a digest link. |
| **Keep healthy** | Vault health finds duplicates, orphans, dead links, stale notes and unlinked mentions; proposals are reviewed, never applied silently. |
| **Remember** | Entities, mentions, salience and "what do I know about X" across the vault. |
| **Own it** | Markdown plus a disposable SQLite index; backup, restore, export and import; no telemetry. |

### Search and answers

<p align="center">
  <img src="docs/images/search.png" width="820" alt="Hybrid search results with sources">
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

### Notes that behave like files

- Wikilinks and backlinks; renaming rewrites inbound links.
- Typed properties (`status`, `priority`, `reviewed`, …) drive filters, sorting
  and table, board and calendar layouts.
- Saved views remember layout, grouping and columns and survive a reload.
- Revisions and restore; delete moves to `.engram-trash`, never unlinks.
- A link graph and a per-note neighbourhood, capped for large vaults.
- Daily notes from a template, with date navigation.
- "Open in Obsidian" when the vault already is an Obsidian vault.

### Capture from anywhere

| Where | How |
|---|---|
| Browser | `Ctrl/Cmd+Shift+N` or `Alt+N`; drop files anywhere; bookmarklet for a selection |
| Phone | PWA share target, or install the app |
| Telegram | Bot token in Settings → Privacy |
| Voice | Record in quick capture; STT goes to your endpoint |
| Files | Markdown, text, PDF; audio via `engram audio file.m4a` |
| URL | Paste it; private/loopback/metadata addresses are refused |
| Existing library | Evernote, Readwise, or a markdown folder from Notion, Logseq or Obsidian |

### Offline, honestly

The PWA precaches the **shell** and keeps the last opened notes in IndexedDB.
Captures and edits made offline queue locally and flush on reconnect. A
conflict shows **pending / conflict / failed** with keep-mine, keep-theirs or
keep-both — never a silent overwrite. Search, answers and indexing still need
the server; the UI says so.

## Is engram for you?

**Built for people who…**

- already keep notes as markdown and want search and cited answers over them;
- care about local-first storage and a disposable index;
- are comfortable running a small local server;
- read a lot and want highlights to come back as review;
- want the same vault through a GUI, CLI, HTTP API and MCP.

**Reach for a different tool if you need…**

- real-time multiplayer editing or comments;
- a zero-setup hosted SaaS;
- a mobile-first WYSIWYG editor more than retrieval;
- enterprise connectors, permissions and audit as the primary feature.

That is a scope statement, not a defect list: engram stays single-user and
local-first on purpose.

### Where it fits

| If your centre of gravity is… | Reach for |
|---|---|
| A folder you fully own, with a strong editor and plugins | Obsidian — engram can share the same vault |
| Databases, collaboration and a hosted workspace | Notion |
| Outlining, daily notes and a local graph | Logseq |
| Read-it-later and highlights | Readwise Reader |
| Search, cited answers and agents over your own markdown | engram |

## Privacy is a feature

| Data | Where it goes |
|---|---|
| Notes, highlights, review history | Your disk (`vault/` + `data/`) |
| Search and embeddings | `hash` is built in and sends nothing. `local` runs on your machine. `api` sends chunk text to the endpoint you configure (Ollama on localhost by default). |
| Answers | Your configured OpenAI-compatible endpoint |
| URL capture | The URL you gave, with private ranges blocked on every redirect |
| Voice | Your configured STT endpoint |
| Telemetry | **None** |

The `local` embedder may download model weights once. The audit log stores
model, purpose, token counts, latency and a prompt
**hash** — never the prompt or note text. Secrets are write-only in the UI and
masked in the API. See [`docs/privacy.md`](docs/privacy.md).

## Install

| Path | Command | Notes |
|---|---|---|
| Source (current `main`) | `pip install -e .` | Python 3.11+ |
| With uv | `uv pip install -e .` | uses the active `.venv` |
| Local embeddings | `pip install -e ".[local]"` | `sentence-transformers`, fully offline |
| PDF/HTML parsers | `pip install -e ".[parsers]"` | PyMuPDF + trafilatura |
| MCP | `pip install -e ".[mcp]"` | `engram mcp` |
| Docker | `docker build -f deploy/Dockerfile -t engram .` | multi-stage, non-root, healthcheck |
| Tagged wheel or image | [Releases](https://github.com/michaelatamuk/engram/releases) | tags track release versions |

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
a default, a reset, an impact preview and a "What does this mean?" disclosure.
Safe settings hot-reload; the rest show a restart banner.

## Backup and export

```bash
engram backup ~/engram-backup.zip            # vault + SHA-256 manifest
engram backup ~/engram-backup.zip --with-index
engram restore ~/engram-backup.zip --force   # verifies first, then rebuilds
engram export --vault ~/engram-vault.zip
engram export --note README.md --html
engram export --digest
```

The same actions exist in Settings. A restore refuses a non-empty vault unless
you pass `--force`, and every checksum is verified before a byte is written.

## CLI, compactly

```bash
engram ingest                 # reconcile the index with vault/
engram find "index"           # no model needed; use a word from your notes
engram ask "how does search work?"
engram add "..." --tag ops    # inbox/
engram digest [--write]       # what to look at today
engram related README.md      # nearby notes with a reason
engram propose                # merge/link suggestions, never applied silently
engram import path/to/folder  # markdown folder or .enex
engram readwise export.csv    # bring an existing library
engram audio meeting.m4a      # transcribe into the inbox
engram saved --add welcome --query "welcome" --frequency daily
engram research               # run due saved searches
```

The `atlas` examples in this README use the demo vault in
[`examples/vault/`](examples/vault/); copy it to `vault/` to follow them exactly.

The full command reference lives in [`docs/user-guide.md`](docs/user-guide.md).

## Docs

| | |
|---|---|
| [User guide](docs/user-guide.md) | install, capture, search, reading, backup |
| [GUI](docs/gui.md) | routes, tokens, keyboard, plain-language dictionary, budgets |
| [Usability pass](docs/usability.md) | ten first-run tasks and what broke |
| [Architecture](docs/architecture.md) | layers and the one-way dependency rule |
| [Retrieval](docs/retrieval.md) | fusion, filters, chunking, reranking |
| [Memory](docs/memory.md) | entities, salience, mentions and recall |
| [Agent memory](docs/agent-memory.md) | scopes, remember/recall/forget, approvals, M0–M9 |
| [Deployment](docs/deployment.md) | Docker, TLS, tunnel, Render |
| [Troubleshooting](docs/troubleshooting.md) | failures we actually reproduced |
| [Privacy](docs/privacy.md) | every egress flow, what is logged |
| [Evaluation](docs/eval.md) | deterministic CI gate and the manual real-embedder run |
| [Release](docs/release.md) | wheel/image flow and the cosign keyless steps |
| [Migrating to 0.2](docs/migration-0.2.md) | removed aliases and their replacements |
| [ADRs](docs/decisions/) | the decisions behind the shape |
| [Roadmap](docs/roadmap.md) | the closed 0.2 plan |
| [Competitive gaps](docs/competitive-gaps.md) | 0.3–1.0 plan, UI exposure and risks |

## Status

The 0.2 roadmap is closed; UI parity (U1–U6) is on `main`. Some later slices
are already merged too: capture (C0–C2a), daily notes (K1), table/board/calendar
views (K3a/K3b) and vault health (K4). The last tagged release is `v0.1.3`.

The current line is **0.3 — capture and first run**. C0, C1 and C2a are done;
C2b (Roam/Apple Notes), C3 (OCR), C4 (iOS capture) and C5 (email/meeting) are
open. 0.4–1.0 are planned in
[`docs/competitive-gaps.md`](docs/competitive-gaps.md). Versions are milestone
cuts, not a promise that every item in the plan ships before the next tag.

## Develop

```bash
python -m unittest discover -s tests -t . -v   # Python suite
lint-imports                                    # layer contracts
npm --prefix web ci
npm --prefix web run typecheck
npm --prefix web run lint                       # Biome
npm --prefix web run test                       # Vitest
npm --prefix web run e2e                        # Playwright: flow, PDF, axe, mobile
npm --prefix web run build                      # emits src/engram/interfaces/web/dist
engram eval --baseline eval/baseline.json       # recall@5 / MRR / nDCG@5 gate
```

The API publishes an OpenAPI 3.1 document at `GET /api/openapi.json` from the
Pydantic request and response models in `interfaces/web/`; the same models
validate the real responses in tests. FastAPI serves the document directly.
`python scripts/export_openapi.py && npm --prefix web run api:types` regenerates
`web/openapi.json` and the TypeScript definitions; CI fails if they drift.

CI runs ruff, mypy, `lint-imports`, Biome, the Python suite, Playwright e2e,
the web checks, CycloneDX SBOM generation, the wheel build and the size budget.
The committed retrieval baseline uses the deterministic `hash` embedder
(recall@5 **0.860**); real-model numbers live separately in
`eval/questions.real.yaml` and never replace the gate.

## Contributing

Issues and pull requests are welcome. Start with
[`docs/architecture.md`](docs/architecture.md) and the structural gates in
`tests/unit/test_layout.py`; keep ruff, mypy, `lint-imports` and the web checks
green. For a security report, use GitHub's private vulnerability reporting on
the Security tab rather than a public issue.

## License

MIT. See [`LICENSE`](LICENSE).
