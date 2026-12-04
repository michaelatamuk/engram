<p align="center">
  <img src="web/public/icons/icon-192.png" width="84" alt="engram">
</p>

<h1 align="center">engram</h1>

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
  <img src="docs/images/search.png" width="920" alt="engram search: one global field, grouped results, cited-answer action">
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

- [Why engram](#why-engram)
- [What you get](#what-you-get)
- [Quick start](#quick-start)
- [See it](#see-it)
- [Is engram for you?](#is-engram-for-you)
- [How it works](#how-it-works)
- [Privacy](#privacy)
- [Docs](#docs)
- [Status](#status)
- [Develop](#develop)
- [Security](#security)
- [Contributing](#contributing)

</details>

---

## Why engram

A folder of markdown is the source of truth for your notes. Attachments and
PDFs stay as ordinary files beside them, and engram builds a **disposable
index** next to the vault, then adds the things a folder cannot:

- **Find what you meant**, not only what you typed — exact words and meaning,
  fused into one ranked list.
- **Answer with citations** — every generated answer points at the passages it
  came from.
- **Keep it portable** — delete `data/`, rebuild the index, keep every note.
  No cloud account, no proprietary database, no telemetry.

engram is not another notes app. It is a retrieval and reading layer over the
folder you already keep.

## What you get

| | |
|---|---|
| **Capture** | Browser hotkey and bookmarklet, phone share target, Telegram, voice, files, URLs, IMAP email and calendar invites. Offline captures queue and flush on reconnect. |
| **Search and answer** | One global field on every page; FTS5 and vectors fused with reciprocal rank fusion; `tag:`/`path:`/`after:` filters; result scopes for notes, highlights and tags; **Generate answer** streams a cited response. |
| **Write** | Notes, clickable wikilinks and embeds, typed properties, table/board/calendar views, saved views, revisions, trash, a link graph and revocable read-only share links. |
| **Library and review** | Saved articles and PDFs, highlights with offsets and page rectangles, highlight-to-note, re-anchoring after edits, 1/3/7/21/60-day review. |
| **Remember** | Personal facts (`engram remember`) with annual reminders and expiry, entities, mentions, salience and "what do I know about X" across the vault. |
| **Today and healthy** | A daily briefing with open tasks, due dates, repeats and upcoming meetings; Today's note from a template; a weekly review note; an iCalendar feed; and a vault-health report for duplicates, orphans, dead links, stale notes and unlinked mentions. |
| **Own it** | Markdown notes, ordinary attachments and a disposable SQLite index; Evernote/Readwise/Roam/HTML import; plain and password-encrypted backup, restore, vault and static-site export; git status/commit/pull/push in Settings; no telemetry. |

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

Want the exact `atlas` demo from the screenshots? Copy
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

## See it

<p align="center">
  <img src="docs/images/today.png" width="450" alt="Today: open tasks, due dates, unanswered questions and a note worth revisiting">
  <img src="docs/images/notes.png" width="450" alt="Notes: title-first table with property filters, sort, views and saved views">
</p>

<p align="center">
  <img src="docs/images/reader.png" width="820" alt="Library reader with highlights, comments and review actions">
</p>

## Is engram for you?

**Built for people who…**

- already keep notes as markdown and want search and cited answers over them;
- want your notes to stay on your machine and the index to be disposable;
- are comfortable running a small local server;
- read a lot and want highlights to come back as review;
- want the same vault through a GUI, CLI, HTTP API and MCP.

**Reach for a different tool if you need…**

- real-time multiplayer editing or comments;
- a zero-setup hosted SaaS;
- a mobile-first WYSIWYG editor more than retrieval;
- enterprise connectors, permissions and audit as the primary feature.

That is a scope statement, not a defect list: engram stays single-user and
on your machine on purpose.

### Where it fits

| If your centre of gravity is… | Reach for |
|---|---|
| A folder you fully own, with a strong editor and plugins | Obsidian — engram can share the same vault |
| Databases, collaboration and a hosted workspace | Notion |
| Outlining, daily notes and a local graph | Logseq |
| Read-it-later and highlights | Readwise Reader |
| Search, cited answers and agents over your own markdown | engram |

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
