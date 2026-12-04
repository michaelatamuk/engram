<p align="center">
  <img src="web/public/icons/icon-192.png" width="84" alt="Engram">
</p>

<h1 align="center">Engram</h1>

<p align="center">
  <strong>Your notes stay markdown. Your memory gets a search engine.</strong><br>
  A private knowledge base for the files you already own.
</p>

<p align="center">
  <a href="https://github.com/michaelatamuk/engram/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/michaelatamuk/engram/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-1f6feb">
  <img alt="PWA" src="https://img.shields.io/badge/PWA-offline%20shell-d97706">
  <img alt="MIT" src="https://img.shields.io/badge/license-MIT-2ea043">
  <img alt="Status" src="https://img.shields.io/badge/status-0.3%20dev-d97706">
</p>

<p align="center">
  <picture>
    <source media="(max-width: 720px)" srcset="docs/images/hero-mobile-tile.svg">
    <img src="docs/images/hero-2026-clean.svg" width="920" alt="Your folder becomes search, cited answers and review with Engram">
  </picture>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#what-you-get">What you get</a> ·
  <a href="#is-engram-for-you">Is it for you?</a> ·
  <a href="#privacy">Privacy</a> ·
  <a href="#docs">Docs</a>
</p>

<details>
<summary>Contents</summary>

- [Why Engram](#why-engram)
- [What you get](#what-you-get)
- [See it](#see-it)
- [Is Engram for you?](#is-engram-for-you)
- [Privacy](#privacy)
- [Quick start](#quick-start)
- [How it works](#how-it-works)
- [Docs](#docs)
- [Status](#status)
- [Develop](#develop)
- [Security](#security)
- [Contributing](#contributing)

</details>

---

## Why Engram

You already have the notes. Engram makes them answer back.

- **Search that understands meaning.** Exact and semantic results in one ranked
  list.
- **Answers with receipts.** Generate a cited answer; every claim links to the
  passage behind it.
- **A reading loop, not a graveyard.** Save articles and PDFs, highlight,
  comment, and resurface them in review.
- **Yours, on disk.** Markdown, plain attachments and a disposable index. No
  account, no telemetry.

Not another notes app: a retrieval and reading layer over the folder you
already keep.

## What you get

| | |
|---|---|
| **Search** | One field on every page. Exact and semantic results, scoped to notes, highlights and tags. |
| **Answer** | A cited answer for the query, with numbered sources. |
| **Capture** | Hotkey, share target, voice, URL, email and files; an offline queue. |
| **Import** | EPUB books, VTT/SRT transcripts, CSV tables, source files, browser bookmarks and history, OPML and RSS/Atom feeds (files or URLs), chat exports, images (OCR when installed), .eml email and .mbox threads become notes with provenance. |
| **Write** | Markdown, wikilinks, typed properties, table/board/calendar views, saved views and share links. |
| **Library and review** | Articles, PDFs, EPUB books and transcripts, highlights and comments, 1/3/7/21/60-day review. |
| **Today** | Tasks, due dates, repeats, meetings, a weekly review and health checks. |
| **Own it** | Plain files, a disposable index, import/export/backup, git and no telemetry. |

### What goes in

Every source becomes a note with provenance: markdown, PDFs and saved pages;
EPUB books and VTT/SRT transcripts; CSV tables, source files, browser
bookmarks and browser history, OPML and RSS/Atom feeds, chat exports, images,
.eml email and .mbox threads; calendar and voice. Import a single source from
**Library → Import file**, or
bulk exports from **Settings → Import and restore**. One vault, one search, one
review loop.

## See it

<p align="center">
  <img src="docs/images/demo.gif" width="820" alt="Demo: open Engram, search for atlas, then open the note">
</p>

| | |
|:--:|:--:|
| <strong>Find what you meant</strong><br><img src="docs/images/search.png" width="440" alt="Search: one global field, grouped results and cited-answer action"> | <strong>See how your notes connect</strong><br><img src="docs/images/graph-2026.png" width="440" alt="Link explorer: the neighbourhood around a note and its connections"> |
| <strong>Everything you need today, in one place</strong><br><img src="docs/images/today.png" width="440" alt="Today: open tasks, due dates and reviews"> | <strong>Read once, remember later</strong><br><img src="docs/images/reader.png" width="440" alt="Reader: article, highlights and comments"> |

## Is Engram for you?

**Built for** people who keep notes as markdown, want local search and cited
answers, read a lot, and are comfortable running a small local server.

**Not for** real-time collaboration, a zero-setup hosted workspace, a
mobile-first WYSIWYG editor, or enterprise permissions as the core product.

It stays single-user and local on purpose.

### Where it fits

| If your centre of gravity is… | Reach for |
|---|---|
| A folder you fully own, with a strong editor and plugins | Obsidian |
| Databases, collaboration and a hosted workspace | Notion |
| Outlining, daily notes and a local graph | Logseq |
| Read-it-later and highlights | Readwise Reader |
| Search, cited answers and agents over your own markdown | Engram |

Already in Obsidian? Point Engram at the same vault. It reads the folder
without taking it over.

## Privacy

| Data | Where it goes |
|---|---|
| Notes, highlights, review history | Your disk (`vault/` + `data/`) |
| Search and embeddings | `hash` is built in and sends nothing. `local` runs on your machine. `api` sends chunk text to the endpoint you configure (Ollama on localhost by default). |
| Answers | Your configured OpenAI-compatible endpoint |
| URL capture | The URL you gave, with private ranges blocked on every redirect |
| Voice | Your configured STT endpoint |
| Telemetry | **None** |

The `local` embedder may download model weights once. The audit log stores
model, purpose, token counts, latency and a prompt **hash** — never the prompt
or note text. Secrets are write-only in the UI and masked in the API. See
[`docs/privacy.md`](docs/privacy.md).

## Quick start

From a checkout:

```bash
git clone https://github.com/michaelatamuk/engram.git
cd engram
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
export ENGRAM_EMBED=hash      # or api; keep it for ingest and serve
engram doctor
engram ingest
engram serve
```

Open **http://127.0.0.1:7843**. The first run creates `vault/`; the starter
vault is enough to try the UI.

On Windows PowerShell:

```powershell
$env:ENGRAM_EMBED = "hash"
engram doctor
engram ingest
engram serve
```

> The index records the embedder. Using `hash` for `ingest` and `api` for
> `serve` produces a mismatch and an empty search. Set `ENGRAM_EMBED` once in
> the environment or in `settings.toml` and keep it stable.

Want the exact `atlas` demo? Copy
[`examples/vault/`](examples/vault/) over `vault/` (or point `ENGRAM_VAULT` at
it) and run `engram ingest`. Otherwise use a term from your own notes.

### Other install paths

| Path | Command |
|---|---|
| uv | `uv venv && uv pip install -e . && uv run engram serve` |
| pipx | `pipx install . && engram serve` |
| Docker | `docker build -f deploy/Dockerfile -t engram .`<br>`docker run --rm -p 8080:8080 -e ENGRAM_TOKEN=secret engram` |
| Local embeddings | `pip install -e ".[local]"` |
| PDF/HTML parsers | `pip install -e ".[parsers]"` |
| OCR for images | `pip install -e ".[ocr]"` and install the `tesseract` binary |
| MCP | `pip install -e ".[mcp]"` |

The Docker image ships the demo vault, runs as a non-root user and rebuilds
the index at boot. For a personal vault, mount it and read
[Deployment](docs/deployment.md) first.

### Answers

Search works without an LLM: type in the global field at the top (or press
`/`) and hit Enter. Results are scoped to All, Notes, Highlights and Tags.
**Generate answer** turns the same query into a streaming answer with numbered
sources. Answers need an OpenAI-compatible endpoint:

| Endpoint | Base URL | Example model |
|---|---|---|
| Ollama, local | `http://localhost:11434/v1` | `qwen2.5:14b` |
| DeepSeek | `https://api.deepseek.com` | `deepseek-chat` |
| LM Studio | `http://localhost:1234/v1` | your model |

```bash
export ENGRAM_LLM_BASE_URL=http://localhost:11434/v1
export ENGRAM_LLM_MODEL=qwen2.5:14b
export ENGRAM_LLM_API_KEY=ollama
engram ask "what did I decide about index storage?"
```

Or change it in **Settings → Answers**. A chat-model change does not re-index.
An embedding-model change does: run `engram ingest --reset`.

## How it works

Markdown and attachments stay in `vault/`; the SQLite index in `data/` is
disposable and can be rebuilt at any time. A model change affects only the
index, never a note.

```mermaid
flowchart LR
  V["vault/<br/>plain .md"] --> P["parse &amp; chunk"]
  P --> I[("SQLite<br/>FTS5 + vectors")]
  I --> R["hybrid retrieval<br/>+ optional rerank"]
  R --> A["answer<br/>with numbered sources"]
  I --> U["GUI · CLI · MCP<br/>library · review · today"]
  A --> U
```

## Docs

| | |
|---|---|
| [User guide](docs/user-guide.md) | install, capture, search, reading, backup |
| [GUI](docs/gui.md) | routes, tokens, keyboard, budgets |
| [GUI 2026 redesign](docs/gui-2026-redesign.md) | shipped search-first shell, page frame, palette and PWA icon rules |
| [Usability pass](docs/usability.md) | ten first-run tasks and what broke |
| [Architecture](docs/architecture.md) | layers and the one-way dependency rule |
| [Retrieval](docs/retrieval.md) | fusion, filters, chunking, reranking |
| [Memory](docs/memory.md) | entities, salience, mentions and recall |
| [Agents](docs/agents.md) | MCP transports, tokens, read-only mode, approvals and audit |
| [Agent memory](docs/agent-memory.md) | scopes, remember/recall/forget, approvals, M0–M9 |
| [Deployment](docs/deployment.md) | Docker, TLS, tunnel, Render |
| [Troubleshooting](docs/troubleshooting.md) | failures we actually reproduced |
| [Privacy](docs/privacy.md) | every egress flow, what is logged |
| [Evaluation](docs/eval.md) | deterministic CI gate and the real-model run |
| [Competitive gaps](docs/competitive-gaps.md) | 0.3–1.0 plan, UI exposure and risks |
| [Roadmap](docs/roadmap.md) | the closed 0.2 plan |
| [ADRs](docs/decisions/) | the decisions behind the shape |

## Status

The 0.2 roadmap is closed; UI parity (U1–U6) is on `main`. Some later work is
already merged too: capture (C0–C2a), daily notes (K1), table/board/calendar
views (K3a/K3b) and vault health (K4). K2 (wikilinks, embeds, rename rewrite,
export), K5 (similarity-based proposals), C2b (Roam and Apple Notes/HTML) and
A0 v1 (read-only HTTP MCP, approval and audit) are on `main`;
their remaining exit checks are tracked in
[`docs/competitive-gaps.md`](docs/competitive-gaps.md). The last tagged release
is `v0.1.3`.

The current line is **0.3 - capture and first run**. C2b (fidelity fixtures and
attachment edge cases), C3 (OCR), C4 (iOS capture) and C5 (email/meeting) are
open.
EPUB, VTT/SRT transcripts, CSV, source files, browser bookmarks, OPML and
RSS/Atom feeds, chat exports, images, .eml email and .mbox threads now import
as notes. Image OCR runs when the optional `ocr` extra and tesseract are
installed, and IMAP pulls group repeated subjects into thread notes. **Add
feed** fetches unseen RSS/Atom entries into Library. Large fenced code blocks
are split into fenced, searchable chunks. Each source lands as a note, not a
new silo.

Versions are milestone cuts, not a promise that every item in the plan ships
before the next tag.

## Develop

<details>
<summary>Commands, checks and the OpenAPI contract</summary>

```bash
python -m unittest discover -s tests -t . -v   # Python suite
lint-imports                                    # layer contracts
npm --prefix web ci
npm --prefix web run typecheck
npm --prefix web run lint                       # Biome
npm --prefix web run test                       # Vitest
npm --prefix web run e2e                        # Playwright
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

</details>

## Security

Report vulnerabilities privately through GitHub's Security tab; do not open a
public issue for an exploitable bug. The server binds to localhost by default.
If you expose it, set `ENGRAM_TOKEN` and `ENGRAM_ALLOWED_HOSTS`, terminate TLS
at a proxy, and run exactly one worker. See [`SECURITY.md`](SECURITY.md).

## Contributing

Issues and pull requests are welcome. Start with
[`CONTRIBUTING.md`](CONTRIBUTING.md), [`docs/architecture.md`](docs/architecture.md)
and the structural gates in `tests/unit/test_layout.py`.

## License

MIT. See [`LICENSE`](LICENSE).
