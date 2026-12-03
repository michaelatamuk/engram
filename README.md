# engram

A personal knowledge base: markdown lives in a folder, and on top of it —
hybrid search and cited answers.

**Core principle:** knowledge is `.md` files in `vault/`. The index in `data/`
is derived: delete it and rebuild at any time. Nothing important lives only
in the database.

## Quick start

```bash
pip install -e .
engram doctor
engram ingest
engram find "why we dropped Kafka"
engram ask  "what did I decide about index storage?"
engram config list
engram config set answers.model llama3
```

`engram doctor` checks the environment before anything else: Python version,
vault writability, index state, whether the configured model matches the
index, and endpoint reachability. `-v` logs what happens to stderr.

Without installing, straight from a checkout:

```bash
PYTHONPATH=src python -m engram ingest
PYTHONPATH=src python -m engram find "Kafka"
```

A first run creates `vault/` if it is missing. Start from `examples/vault/`
to see the expected shape.

`engram ingest` mirrors the index to the vault: notes you deleted, emptied or
renamed leave the index on the next run. `--no-reconcile` keeps them.

## Capture

```bash
engram add "a thought" --tag ops        # text
pbpaste | engram add                    # stdin
engram add --file notes.md              # a file
engram add --url https://example.com/a  # a web page
engram triage                           # inbox notes without tags
engram watch                            # re-index when the vault changes
engram import ~/export                  # a folder of markdown
engram import ~/Evernote.enex           # an Evernote export
ENGRAM_TELEGRAM_TOKEN=... engram telegram  # capture from a chat
engram entities --rebuild               # extract people, projects, systems
engram memory "atlas search"            # what the base knows, in time order
```

Captures land in `inbox/` with front matter and are deduplicated by content
hash. URL capture refuses private, loopback and metadata addresses on every
redirect hop. The watcher also runs inside `engram serve`; set
`ENGRAM_WATCH=off` to disable it.

The same capture paths exist in the browser: `Ctrl+Shift+N` (or `Alt+N`) opens
quick capture for text, tags, a URL and voice (`ENGRAM_STT_MODEL`, default
`whisper-1`); dragging files anywhere uploads them. Markdown and text become
notes, images and documents go to `attachments/` (25 MB, deduplicated by hash)
and resolve through `GET /api/attachment`.

## Offline and mobile

On HTTPS or localhost the client installs as an app: a versioned service worker
precaches the shell, the manifest carries 192/512/maskable icons and a phone
share target, and small screens get a bottom bar. The last opened notes are
readable offline from IndexedDB. Captures and edits made offline queue locally
and flush on reconnect; a conflicting edit shows **pending**, **conflict** or
**failed** with keep-mine / keep-theirs / keep-both rather than overwriting.
Search, answers and indexing still require the server. Turn the whole feature
off with `privacy.offline_app = false` (or `ENGRAM_PWA=off`).

## Reading and review

Save a URL from **Reading**; the page text is extracted once and kept in
`reading/` with its source, author and status, so the original can disappear.
The reader uses a 65-character measure, keeps progress, and supports `j`/`k`.
Select text and press `h` (or use the keyboard selection) to make a highlight
with an optional comment. Highlights keep their offsets and quote, survive
edits by re-anchoring, become ordinary searchable passages, and can turn into
a linked note in one click. PDFs use their text layer with page numbers and
normalised rectangles. Due highlights return on a 1, 3, 7, 21, 60-day schedule
in **Review** (`1`, `2`, `3`) and in the digest, capped at 20 a day.
`engram readwise export.csv|json` imports an existing Readwise library.

## Notes

```bash
engram links --for notes/kafka.md   # backlinks and outgoing links
engram links --broken               # dangling wikilinks
engram history notes/kafka.md       # revision snapshots
engram restore notes/kafka.md --revision <sha>
engram rm notes/kafka.md            # move to .engram-trash
engram trash                        # what is in there
engram propose                      # merge and link suggestions
engram proposals --accept 3         # apply one, reversibly
engram contradictions               # conflicting notes, needs a model
```

## Resurfacing

```bash
engram digest                       # what to look at today
engram digest --write               # save it as notes/digest/<date>.md
engram related notes/kafka.md       # notes near this one, with a reason
engram saved --add atlas --query "Atlas Search"
engram saved                        # list saved searches
```

The digest collects recent changes, open checkboxes, notes from this day in a
previous year, projects in motion, searches that returned nothing, one note
worth revisiting, and what saved searches found today. The digest file itself
is excluded from its own inputs.

`[[wikilinks]]` are parsed on ingest; renaming a note rewrites inbound links.
`engram rm` trashes instead of deleting, and `.engram-trash` is excluded from
the index. MCP writes go through the same `api.write_note` path as the CLI.

## Layout

```
src/engram/
├── core/          pure logic: chunking, ranking, prompt text
├── store/         SQLite, schema.sql, vector math
├── providers/     embeddings and chat models
├── parse/         markdown, pdf, html -> text
├── api.py         use cases: ingest, search, answer, stats
└── interfaces/    cli, web, mcp
web/               TypeScript client: Vite + Preact (ADR-0005)
tests/             unit and integration, stdlib unittest
eval/              retrieval quality harness
deploy/            Dockerfile, Render blueprint, tunnel notes
docs/              architecture, retrieval, deployment, ADRs
scripts/           dev, reset, tunnel helpers
examples/vault/    sample content, safe to commit
```

Dependencies point one way: `interfaces → api → {core, store, providers}`.
`core` imports nothing from the project, so it is tested without a database
or a network.

## Models

Configuration resolves as **defaults < `settings.toml` < environment**. The
file lives in `ENGRAM_HOME/settings.toml`; the Settings page edits it, and
`engram config list|get|set|unset|export|import` does the same from a terminal.
A value fixed by the environment is shown as locked in the GUI.

| Variable | Default | Meaning |
|---|---|---|
| `ENGRAM_HOME` | cwd | root for `vault/`, `data/` and `settings.toml` |
| `ENGRAM_VAULT` | `$ENGRAM_HOME/vault` | folder with the knowledge |
| `ENGRAM_DB` | `$ENGRAM_HOME/data/index.db` | index file |
| `ENGRAM_EMBED` | `api` | `api` / `local` / `hash` |
| `ENGRAM_EMBED_MODEL` | `bge-m3` | embedding model name |
| `ENGRAM_EMBED_BASE_URL` | `http://localhost:11434/v1` | OpenAI-compatible endpoint |
| `ENGRAM_LLM_MODEL` | `qwen2.5:14b` | model used for answers |
| `ENGRAM_STT_MODEL` | `whisper-1` | speech-to-text model for voice capture |
| `ENGRAM_TOKEN` | unset | enables HTTP Basic auth on the web UI |

Three embedding backends:

- **api** — any OpenAI-compatible server: Ollama, vLLM, OpenAI.
- **local** — `sentence-transformers`, fully offline (`pip install -e .[local]`).
- **hash** — no model, no network; plumbing tests only, literal word overlap.

Switching models requires a rebuild: `engram ingest --reset`.

## Web UI

```bash
engram serve              # http://127.0.0.1:7843
engram serve --port 0     # any free port
```

The client lives in `web/` (Vite + TypeScript + Preact):

```bash
npm --prefix web install
npm --prefix web run build      # emits src/engram/interfaces/web/dist
engram serve
```

The server serves the built client and falls back to `index.html` for client
routes. Without a build it shows a page telling you to run the build; the CLI
and MCP do not need it.

Search, cited answers, and a click on a result expands the full chunk. If
the port is taken the server picks a free one and prints the real address.

**The UI serves every note.** Set `ENGRAM_TOKEN` before binding to a public
address; HTTP Basic auth then applies (any username, the token as password).

## Deploy

```bash
docker build -f deploy/Dockerfile -t engram .
docker run -p 8080:8080 -e ENGRAM_TOKEN=secret engram
```

The image ships `examples/vault` and rebuilds the index at boot, so no
persistent disk is needed. `deploy/render.yaml` is a Render blueprint; a
Cloudflare tunnel keeps the vault on your machine — see
`deploy/cloudflared.md`.

## MCP

```bash
engram mcp
```

Tools: `search_notes`, `ask_notes`, `read_note`, `write_note`.

## Tests and quality

```bash
python -m unittest discover -s tests -t . -v    # behaviour
engram eval --baseline eval/baseline.json       # retrieval quality
```

`engram eval` reports recall@5, MRR and nDCG@5 over `eval/questions.yaml`,
and fails when recall drops more than two points. The baseline records the
conditions it was measured under — model, dimension, chunk size, corpus
hash — and comparison is refused when any of them differ. CI runs the same
thing against `eval/corpus`.

The committed baseline is measured with the `hash` embedder on purpose: it is
deterministic, needs no network, and leaves room above it (recall 0.86).
Numbers from a real model are recorded separately with
`eval/questions.real.yaml`.

## Roadmap

`docs/roadmap.md` - 15 slices, 204 checkboxes: from index correctness and a
real evaluation gate, through capture, memory and the GUI, to offline use and
release.

Milestone **M1** (S0, S1, S2, S7, S8) is the point where this becomes an app
you can actually use; everything after it is what makes it a second brain
rather than a search box.
