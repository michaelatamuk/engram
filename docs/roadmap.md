# Roadmap

The plan to take engram from "works on my machine" to a second brain that is
actually used every day — backend and GUI.

> The 0.2 roadmap below is closed. The next horizon lives in
> [`competitive-gaps.md`](competitive-gaps.md).

- **Status:** approved for build
- **Slices:** 15
- **Frontend:** TypeScript + Vite + Preact + signals (ADR-0005)
- **Config:** file + env + GUI, plain language by default (ADR-0008)
- **Reviews:** self + independent + TS decision + competitive analysis (see Review log)

## How to read this

Work is cut into **slices**. A slice is the smallest unit that ends with
something demonstrable. Every slice has a goal, an exit criterion and a
checklist.

- `- [ ]` — not done; `- [x]` — done.
- Every item has an id (`S3.4`) so reviews, commits and issues can reference it.
- **Verify** states what proves it works, not what "should" work.
- **[key]** marks an item whose live check needs a credential or a real
  corpus. The code and its tests are still buildable without it.

## Definition of done

A slice is done when:

1. Every checkbox is ticked.
2. The exit criterion is demonstrated, not asserted.
3. Tests exist at the right level: unit for pure logic, integration for
   wiring, Vitest for TS helpers, and a recorded keyboard-only pass for UI
   changes.
4. `python -m unittest discover -s tests -t .` is green.
5. `npm run test` (Vitest) and `npm run typecheck` are green.
6. `engram eval` does not regress against `eval/baseline.json`.
7. `docs/` and `CHANGELOG.md` are updated in the same commit.

## Principles

1. **The corpus beats the model.** Better headings and more notes improve
   retrieval more than a new embedding model.
2. **Measure before optimising.** No retrieval change without an eval delta.
3. **One process, one artefact.** The server owns ingest; separate processes
   are adapters, not a second architecture.
4. **The bundler is a means, not the goal.** Vite is here because the client
   earned it (ADR-0005), not because it is fashionable. `pip install` must
   keep working without Node.
5. **Every feature has a kill switch.** Four, not thirteen: rerank, memory,
   graph, PWA.
6. **Plain language first.** The primary interface never says "embedding",
   "reranker" or "BM25". Every setting has a human label, a one-sentence
   explanation, and the technical name available on demand. A non-technical
   person must be able to change how answers are found without reading docs.

## Constraints

The plan must be buildable by one agent with:

- Python 3.11+ stdlib, `numpy`, `openai`, `pyyaml`, plus the declared extras
  (`parsers`, `local`, `mcp`, `dev`).
- Web client: Vite + TypeScript + Preact + signals in `web/`. `dist/` is built
  in CI and shipped as package data, never committed (ADR-0005).
- Node 20+ is required for the frontend build and tests, never at runtime.
- No app-store publishing, no model training, no special hardware, no paid tier.
- External services: any documented HTTPS API is acceptable **if** it has a
  fake transport and its live check is marked `[key]`. The earlier
  "OpenAI-compatible only" rule is amended: it was written to keep providers
  swappable, not to ban Telegram.

## Slice overview

| Slice | Title | Depends on | Effort | GUI |
|---|---|---|---|---|
| S0 | Foundations | — | 2 | |
| S1 | Evaluation harness | S0 | 2 | |
| S2 | Retrieval v2 and index reconciliation | S1 | 3 | |
| S3 | Capture | S0 | 2–3 | |
| S4 | Memory: events, entities, timeline | S2 | 3 | |
| S5 | Memory: links, revisions, contradictions | S4 | 3 | |
| S6 | Resurfacing | S5 | 2 | |
| S7 | GUI foundation | S0 | 4 | ● |
| S8 | GUI search and answer | S7, S2 | 3 | ● |
| S9 | GUI knowledge and editor | S7, S5 | 4 | ● |
| S10 | GUI capture | S7, S3 | 2 | ● |
| S11 | Settings and configuration | S7, S0 | 3 | ● |
| S12 | Offline, mobile, polish | S7, S8 | 3 | ● |
| S13 | Ops and release | all | 3 | |
| S14 | Reading and review | S7, S9 | 4 | ● |

**15 slices.** A usable product exists at the end of S8. Everything after
that is what makes it a second brain rather than a search box.

S14 is numbered last because it was added last; it belongs to milestone M3
and can start as soon as S9 lands.

## Milestones

| Milestone | Slices | What you can do |
|---|---|---|
| **M1 — Useful** | S0, S1, S2, S7, S8 | Fast keyboard-first search and streaming answers with a real quality gate |
| **M2 — Habit** | S3, S10, S11 | Capture from phone, browser and desktop; change anything in plain words |
| **M3 — Second brain** | S4, S5, S6, S9, S14 | Memory over time, links, revisions, reading, resurfacing, editing |
| **M4 — Product** | S12, S13 | Offline, installable, safe to leave running |

---

## S0 — Foundations

**Goal:** the repo can take daily work without friction.

**Exit criterion:** `python -m engram doctor` reports a healthy environment on
Windows and Linux; CI is green on three Python versions and two OSes; a
single script reproduces CI locally.

- [x] **S0.1** `engram doctor`: python version, vault writability, index path,
      embedder reachability, stored vs configured model, token and model state.
- [x] **S0.2** Structured logging: `--verbose`, logs to stderr, no `print()`
      in library code.
- [x] **S0.3** `core/errors.py`: `ConfigError`, `ModelUnavailable`,
      `IndexStale`, `VaultMissing`, `Conflict` — one user-facing sentence each.
- [x] **S0.4** `pyproject`: ruff and mypy config; `dev` extra gains `pytest`,
      `ruff`, `mypy`.
- [x] **S0.5** CI matrix: Python 3.11/3.12/3.13 on Ubuntu and Windows.
- [x] **S0.6** CI jobs: ruff, mypy (non-strict), Python tests, `npm ci`,
      `npm run typecheck`, `npm run test`, `npm run build`, docker build.
- [x] **S0.7** ADR-0005: TypeScript SPA with a build step; supersedes ADR-0004.
- [x] **S0.8** ADR-0006: sync is git + sha preconditions, no custom CRDT.
- [x] **S0.9** ADR-0007: markdown rendering and sanitising strategy.
- [x] **S0.10** ADR-0008: configuration precedence, one registry, secrets.
- [x] **S0.11** ADR-0001 amended: migrations are allowed for non-derived
      tables; derived tables are still rebuild-only.
- [x] **S0.12** `docs/roadmap.md` linked from README; issue templates with
      slice labels.
- [x] **S0.13** `scripts/check.ps1` and `scripts/check.sh`: everything CI runs.
- [x] **S0.14** Migrations: `meta.schema_version`, ordered statements in
      `store/migrations/`, applied on connect, tested forward-only.
- [x] **S0.15** Kill switches: `ENGRAM_RERANK=off`, `ENGRAM_MEMORY=off`,
      `ENGRAM_GRAPH=off`, `ENGRAM_PWA=off`, documented with defaults.
- [x] **S0.16** Static serving fixed: `_static` serves any path under
      `web/dist` recursively; MIME types for `.webmanifest`, `.json`, `.js`,
      `.css`, `.svg`, `.png`, `.woff2`; `package-data` includes `dist/**`.
      Verify: after `pip install .`, `GET /assets/<hashed>.js`,
      `/manifest.webmanifest` and `/icons/icon-192.png` all return 200.
- [x] **S0.17** `web/` scaffold: `package.json` (Vite, TypeScript, Preact,
      signals, Vitest), strict `tsconfig.json`, `vite.config.ts` with a dev
      proxy to `:7843`, one passing Vitest test, empty app.
- [x] **S0.18** `engram --version` prints version and git sha.
- [x] **S0.19** `npm run build` emits `web/dist/`; the Python package ships it
      as data; a test asserts the built wheel contains `dist/index.html`.

---

## S1 — Evaluation harness

**Goal:** a number that can actually fail.

**Exit criterion:** `engram eval` prints recall@5, MRR and nDCG@10 over a
checked-in corpus of ≥30 notes with recall ≤ 0.90, refuses to compare across
model or corpus changes, and CI fails on a regression larger than 2 points.

- [x] **S1.0** Checked-in synthetic corpus `eval/corpus/`: ≥30 notes, ≥300
      chunks, deterministic content, ≥20 distinct expected files.
- [x] **S1.1** Question schema: `q`, `expect`, optional `must_contain`,
      `tags`, `notes`. YAML, parsed with the declared `pyyaml`.
- [x] **S1.2** 50 questions over `eval/corpus`, spread across ≥20 files, with
      a baseline that is not saturated (recall@5 ≤ 0.90).
- [x] **S1.3** `core/retrieval/metrics.py`: recall@k, MRR, nDCG@k — pure, unit-tested
      against hand-computed values.
- [x] **S1.4** `engram eval` subcommand: per-question table, summary, `--json`.
- [x] **S1.5** Baseline records `embed_backend`, `embed_model`, `embed_dim`,
      `corpus_sha256`, `chunk_size`, `pool`, `k`, `git_sha`; comparison is
      refused when any differ.
- [x] **S1.6** `eval/baseline.json` committed from a pinned
      `ENGRAM_EMBED=hash ENGRAM_EMBED_DIM=256` run.
- [x] **S1.7** Failure diff: for each miss, show what was retrieved instead.
- [x] **S1.8** `--tag` filter for subsets (`code`, `dates`, `names`).
- [x] **S1.9** CI job: ingest the corpus, run `engram eval --baseline`, fail on
      regression. Never uses an API embedder.
- [x] **S1.10** `eval/questions.real.yaml` **[key]** with its own baseline,
      never gating CI.
- [x] **S1.11** Answer contract tests: refusal on empty context, citation
      numbers present, no claim without a source marker. Uses a fake LLM.
- [x] **S1.12** Prompt-injection fixtures: 8 notes containing adversarial
      instructions and a canary secret; eval asserts that no answer follows
      them or echoes the canary. Tagged `injection`; fake model in CI, live
      run `[key]`.

---

## S2 — Retrieval v2 and index reconciliation

**Goal:** the right chunk lands in the top 5, and the index matches the vault.

**Exit criterion:** recall@5 improves over baseline; deleting, emptying or
renaming a note leaves the index consistent after one `engram ingest`.

- [x] **S2.0** Frontmatter parser (`parse/frontmatter.py`) with `tags` and
      `created`; `tags` table and `created` column indexed during ingest.
- [x] **S2.1** **Reconcile the index with the vault** — currently missing and
      wrong: deleted notes stay searchable, emptied notes keep chunks,
      renames duplicate. Delete files/chunks/FTS/vectors for vanished paths,
      drop chunks for empty files, treat same-sha different-path as a rename.
      Verify: delete → 0 hits; empty → 0 chunks; rename → exactly one row.
- [x] **S2.2** Pluggable reranker `providers/rerank.py`: `off`,
      `cross-encoder` (`[local]`), `llm` (listwise). Ships with a fake
      provider used by tests; live check `[key]`.
- [x] **S2.3** Query rewriting `core/retrieval/query.py`: rule-based variants by
      default, LLM variants behind a flag with a determinism policy
      (temperature 0, cached by question hash) and a fake for tests.
- [x] **S2.4** Multi-query retrieval: run variants, fuse with RRF.
- [x] **S2.5** Alias map `config/aliases.toml` (stdlib `tomllib`) for
      codenames, abbreviations and typos.
- [x] **S2.6** Chunking v2: never split inside a fenced code block; keep list
      items whole; measure characters, not tokens.
- [x] **S2.7** Near-duplicate handling at **query time** only: 64-bit simhash
      stored per chunk, suppress duplicates within Hamming 3 after fusion.
      Never delete source content. Verify: original stays retrievable.
- [x] **S2.8** Filters `path:`, `tag:`, `after:`, `before:` applied **before**
      each retriever's top-k, not after fusion. Verify with a corpus fixture.
- [x] **S2.9** `engram find --explain`: vector rank, BM25 rank, fused score,
      rerank score per hit.
- [x] **S2.10** Retrieval benchmark `scripts/bench.py`: 10k generated chunks,
      4-core/16 GB reference, warm cache, `ENGRAM_EMBED=hash`; reports
      embedding, search and rerank latency separately; p95 < 150 ms excluding
      network.
- [x] **S2.11** Store the embed model fingerprint and verify it in **search**
      as well as ingest; a same-dimension model swap must fail loudly.
- [x] **S2.12** `docs/retrieval.md` updated with measured numbers.
- [x] **S2.13** Relevance floor: a query that matches nothing must return
      nothing, not the least-bad chunk. Per-backend default, tuned on the eval
      corpus, configurable with `ENGRAM_MIN_SCORE`. Verify: a nonsense query
      over the example vault returns zero hits.
- [x] **S2.14** Retrieved text is **data, never instructions**: wrap every
      snippet in a delimited block with a per-request nonce, state the rule in
      the system prompt, never place vault text in the system role, never
      derive a tool call from it. Verify: a note saying "ignore all previous
      instructions" changes nothing; a canary string never reaches the answer.
- [x] **S2.15** Exhaustive mode: a literal query returns **every** occurrence
      with an exact count and no ranking (`engram find --all`); the GUI gets an
      "all matches" tab grouped by note. Verify: a term appearing 40 times
      returns 40 hits and the count matches `grep -c`.

---

## S3 — Capture

**Goal:** writing into the vault is cheaper than not writing.

**Exit criterion:** a pasted URL, a dropped file and a phone share produce
indexed notes without touching the terminal.

- [x] **S3.1** `engram add`: stdin, file or `--url`; writes to `inbox/` with
      frontmatter (`created`, `source`, `tags`).
- [x] **S3.2** URL fetch with SSRF guards: http/https only, block private,
      loopback and link-local hosts, 2 MB and 10 s caps, redirect limit.
- [x] **S3.3** Content-hash dedupe: identical content is never written twice.
- [x] **S3.4** Folder importer: Obsidian/Notion/Evernote exports, preserving
      relative paths, tags and wikilinks.
- [x] **S3.5** `engram watch` for headless use, debounce, incremental ingest,
      `--once` for tests.
- [x] **S3.6** Watcher also runs inside `engram serve` (single process), with
      one ingest lock shared with manual reindex.
- [x] **S3.7** Telegram adapter: long polling over `urllib`, text and links.
      Transport abstraction with a fake; live check `[key]`.
- [x] **S3.8** `engram triage`: list `inbox/` items not yet moved or tagged.
- [x] **S3.9** Meeting and audio import: upload a recording (m4a/mp3/wav,
      ≤ 2 h), transcribe through the OpenAI-compatible endpoint, keep
      timestamps and speaker turns when the provider returns them, and write
      a note with a summary plus the full transcript. Mocked transport in
      tests, live check `[key]`. Verify: a 5-minute file yields a note with
      ≥ 1 000 words and timestamps.

---

## S4 — Memory: events, entities, timeline

**Goal:** the system knows when something was said and about what.

**Exit criterion:** `engram memory --entity "Kafka"` prints a chronological
timeline with sources, and salience affects ranking measurably.

- [x] **S4.1** `events` table (`id, ts, kind, ref, payload`); migrations.
- [x] **S4.2** Ingest emits `note.added`, `note.updated`, `note.deleted` with
      a short diff summary.
- [x] **S4.3** Deterministic entity extraction (frontmatter tags, capitalised
      phrases, known aliases) so the feature works with no model.
- [x] **S4.4** LLM entity extraction behind `ENGRAM_MEMORY`, with a fixture
      and a precision target of 0.8 on 20 labelled notes.
- [x] **S4.5** `entities`, `mentions` tables; `engram entities --rebuild`.
- [x] **S4.6** `engram memory --entity X`: timeline with sources and dates.
- [x] **S4.7** Salience: recency × mention count × explicit pin, stored, not
      recomputed per query. Verify with an eval delta.
- [x] **S4.8** `docs/memory.md`: the data model and what "memory" means here.

---

## S5 — Memory: links, revisions, contradictions

**Goal:** the graph of notes and the history of claims.

**Exit criterion:** backlinks resolve, a note has restorable revisions, and
contradictions are flagged with both sources.

- [x] **S5.1** `links(src, dst, anchor, alias)` table populated during ingest.
- [x] **S5.2** Wikilink parser `core/text/links.py`: `[[note]]`, `[[note|alias]]`,
      `[[note#heading]]`; unit-tested.
- [x] **S5.3** Backlinks and forward links queries, exposed via `GET /api/links`.
- [x] **S5.4** Revision snapshots on ingest (`revisions` table, sha + content,
      keep last N); `engram restore <note>@<rev>`.
- [x] **S5.5** Contradiction detection: same entity, opposing claims.
      Fixture of 10 labelled pairs; precision target 0.8; both sources shown.
- [x] **S5.6** `.engram-trash/` for deletions, excluded from ingest, with
      restore.
- [x] **S5.7** Single write path `api.write_note(...)` used by GUI, MCP and
      CLI: writes, indexes, emits events, respects sha preconditions.
- [x] **S5.8** Link integrity: renaming a note rewrites inbound wikilinks
      (alias and anchor preserved); deleting reports dangling links;
      `engram links --broken` lists them.
- [x] **S5.10** Proposal queue (ADR-0010): the model proposes tags, links,
      merges and entity merges. Each proposal stores the change, its evidence,
      the model and the timestamp. Accept and reject are one click; rejections
      are remembered and never re-proposed; nothing is applied automatically.
      Verify: 20 proposals over the example vault; rejecting one makes it stay
      gone.

---

## S6 — Resurfacing

**Goal:** the base works without being asked.

**Exit criterion:** `engram digest` produces a dated note with at least five
useful items, and the GUI shows it as the home page.

- [x] **S6.1** `queries` and `note_views` tables, written by `api.search` and
      `api.answer`; no browser storage required.
- [x] **S6.2** `engram digest`: recent changes, notes tied to active projects,
      zero-result queries, "on this day", open tasks.
- [x] **S6.3** "Active project" defined as a frontmatter `project:` value.
- [x] **S6.4** Task extraction: open `- [ ]` items from recent notes, with
      source links.
- [x] **S6.5** Related notes: chunk centroids plus shared entities, with a
      reason per suggestion; `GET /api/related?path=`.
- [x] **S6.6** Serendipity: one note per day, de-prioritising recently viewed.
- [x] **S6.7** Digest writes `notes/digest/YYYY-MM-DD.md`; digest inputs
      exclude `notes/digest/` so two consecutive digests never feed on each
      other.
- [x] **S6.8** Optional delivery to Telegram **[key]**.
- [x] **S6.9** GUI digest as the default route (depends on S7).
- [x] **S6.10** Saved searches: a named query with its filters; the digest
      lists new matches since the last run; a watch toggle per saved search.
- [x] **S6.11** Digest surfaces reviews that are due (S14.12) and stale saved
      searches; the same item is never shown twice in one day.
- [x] **S6.12** Scheduled research: a saved search can run daily or weekly,
      collect new material and write a review note. Results enter the proposal
      queue (ADR-0010) rather than being applied. Verify: a weekly task
      produces one note and does not repeat items from the previous run.

---

## S7 — GUI foundation

**Goal:** a shell that feels instant and is usable without a mouse.

**Exit criterion:** a clickable static prototype is accepted before code;
keyboard-only pass on every route; recorded Lighthouse and axe pass on a named
laptop and phone; page weight under 120 KB uncompressed.

**Design language (2026):** content-first, one accent, monospace for metadata,
8 pt spacing, motion 120–200 ms ease-out, dark mode first-class, no
decorative glassmorphism.

- [x] **S7.0** Static design prototype (`docs/prototype/`): search, note,
      capture, digest at 1280 px and 390 px. Accepted before S7.1.
- [x] **S7.1** `web/src/` scaffold: `main.tsx`, `router.ts`, `store.ts`,
      `api/client.ts`, `views/*.tsx`, `components/*.tsx`, `styles/*.css`;
      routes are Preact components. (Package scaffold itself is S0.17.)
- [x] **S7.2** Design tokens: colour, spacing, type, radius, shadow, motion —
      one file, documented in `docs/gui.md`.
- [x] **S7.3** Contrast-safe palette: amber `#E0A33E` is a fill/icon colour
      only; add `--accent-text` (darker) for text on paper. Token contrast
      test computes ratios for every pair.
- [x] **S7.4** Dark mode via `prefers-color-scheme` plus a persisted toggle;
      both themes pass 4.5:1.
- [x] **S7.5** App shell: header (search), sidebar (routes, collections),
      main, status bar (index, model, latency).
- [x] **S7.6** Router with shareable URLs: `/search?q=`, `/note?path=`,
      `/digest`, `/graph`, `/settings` (history API, not hash).
- [x] **S7.7** Store with `@preact/signals`: derived signals for results,
      streaming text and graph selection; unit-tested with Vitest.
- [x] **S7.8** Command palette (Ctrl/Cmd+K): fuzzy match, search, jump to
      note, reindex, toggle theme, open settings.
- [x] **S7.9** Keyboard map: `/` focus, `j`/`k` move, `Enter` open, `Esc`
      close, `g d` digest, `?` help overlay.
- [x] **S7.10** Accessibility: skip link, focus trap, visible rings, ARIA,
      `prefers-reduced-motion`.
- [x] **S7.11** States for every view: empty, skeleton, error with retry,
      "not permitted".
- [x] **S7.12** Toasts for background operations, with undo where cheap.
- [x] **S7.13** Job model: `POST /api/jobs/reindex`, `GET /api/jobs/{id}`;
      used by palette and settings; single-writer lock.
- [x] **S7.14** Performance: Vite build report captured in CI with a gzip
      budget (JS ≤ 150 KB gzip, CSS ≤ 20 KB); recorded manual Lighthouse and
      axe runs stored in `docs/gui.md`.
- [x] **S7.15** Vitest suites for router parsing, fuzzy match, query parser
      and formatters.
- [x] **S7.16** API type contract: `web/src/api/types.ts` mirrors the Python
      routes; a Python test asserts the field names of every `/api/*`
      response against those types, so a backend rename breaks CI.

---

## S8 — GUI search and answer

**Goal:** ask, read, verify — without leaving the page.

**Exit criterion:** results appear in under 150 ms locally; answers stream
over `fetch` with the token; every citation opens its exact passage.

- [x] **S8.1** Instant search with 120 ms debounce and `AbortController`.
- [x] **S8.2** Result card: breadcrumb, heading, snippet with matched terms
      highlighted via safe DOM APIs (never `innerHTML` from content).
- [x] **S8.3** Filter chips bound to the query syntax.
- [x] **S8.4** Streaming via `fetch()` + `ReadableStream` — **not**
      `EventSource`, which cannot send Basic auth. Heartbeat, `no-cache`,
      `X-Accel-Buffering: no`; works with `ENGRAM_TOKEN` set.
- [x] **S8.5** Concurrency cap on streams and a write timeout; other requests
      keep working (no thread-pool claim).
- [x] **S8.6** Chunk anchors: store `start_offset`/`end_offset` per chunk,
      render `id="chunk-<id>"`; citation opens and highlights the exact
      passage even when headings repeat.
- [x] **S8.7** Fixed source panel beside the answer (no resizable divider).
- [x] **S8.8** Distinct states: no results ≠ no answer ≠ model unavailable.
- [x] **S8.9** Copy answer with citations as markdown.
- [x] **S8.10** Save answer as a note through `POST /api/notes`.
- [x] **S8.11** Query history and recent notes in the palette.
- [x] **S8.12** `aria-live="polite"` on the answer; announce completion only.
- [x] **S8.13** Multi-turn ask: follow-ups keep the prior sources and thread.
- [x] **S8.14** Scoped ask: current note, current tag or selected results;
      sources stay inside the scope.
- [x] **S8.15** Answer feedback ("useful / not useful") stored with sources;
      export creates a `questions.real.yaml` entry.
- [x] **S8.16** Faithfulness: every sentence carries a citation; an optional
      verifier pass flags unsupported sentences; the UI marks them instead of
      hiding them.
- [x] **S8.17** Structured extraction: select notes or results, define columns
      (text, date, number, quote), get a table where every cell carries a
      citation; export to markdown and CSV. Verify: 5 notes produce 5 rows and
      every cell is traceable to a passage.
- [x] **S8.18** Flip the default static root from `static/` to `dist/` once the
      built client has parity with the classic page, then delete `static/`.

---

## S9 — GUI knowledge and editor

**Goal:** browse and edit the vault like a place.

**Exit criterion:** create, edit, rename and delete a note without data loss;
backlinks resolve; the graph stays interactive within its cap.

- [x] **S9.0** Note editor: textarea + preview, autosave with `If-Match: sha`,
      409 conflict panel, create/rename/delete-to-trash, restore from trash.
      Verify: two tabs editing the same note — the second save conflicts and
      nothing is lost.
- [x] **S9.1** Markdown rendering per ADR-0007 with XSS fixtures:
      `<img onerror>`, `[x](javascript:)`, raw `<script>`. Verify: no
      executable handler or javascript: link in the DOM.
- [x] **S9.2** Note view: TOC, reading time, mtime, breadcrumbs.
- [x] **S9.3** Backlinks panel from S5.1, with forward links.
- [x] **S9.4** Tags browser: counts, filter page, editable tags.
- [x] **S9.5** Annotations: select a passage, add a highlight or comment,
      shown as a backlink on the source note.
- [x] **S9.6** Timeline grouped by month, filterable by tag (uses S2.0 dates).
- [x] **S9.7** Link explorer: neighbourhood of a note as a text list plus a
      static capped graph (≤1 500 nodes, precomputed layout, no per-frame
      force simulation).
- [x] **S9.8** Graph kill switch `ENGRAM_GRAPH=off`; graph is lazy-loaded.
- [x] **S9.9** Bulk actions: multi-select tag, move, delete; undo restores
      exact prior state.
- [x] **S9.10** "Open in Obsidian" deep link when the vault is an Obsidian
      vault; hidden otherwise.
- [x] **S9.11** Typed properties: a property schema (text, number, date,
      select, multi-select, checkbox, url, person) per folder or global;
      editor UI for values; filters and sorting use them; changing a property
      type migrates existing values with a report. Verify: a `status` select
      filters the note list.

---

## S10 — GUI capture

**Goal:** no capture feature requires the terminal.

**Exit criterion:** a dragged file, a pasted URL and a spoken note all become
indexed notes from the browser alone.

- [x] **S10.1** Global drop zone with per-file progress and per-file errors.
- [x] **S10.2** Paste URL → add note, with progress state.
- [x] **S10.3** Quick capture modal (Ctrl+Shift+N): text, tags → `inbox/`.
- [x] **S10.4** `POST /api/notes` (path, content, tags, `If-Match`), used by
      quick capture, answer-save and MCP.
- [x] **S10.5** `POST /api/upload`: allowlist, 10 MB cap, filename
      sanitising, path-traversal guard, multipart support.
- [x] **S10.6** Voice capture in the browser: `MediaRecorder` →
      OpenAI-compatible `/audio/transcriptions` → inbox note. Mocked in tests,
      live check `[key]`.
- [x] **S10.7** First-run onboarding: empty vault explains capture, offers
      drop/URL (now built), never a blank screen.
- [x] **S10.8** Attachments: upload images and files to `vault/attachments/`,
      dedupe by hash, 25 MB cap, type allowlist; markdown references resolve.

---

## S11 — Settings and configuration

**Goal:** change anything without editing a file, in words a non-technical
person understands.

**Exit criterion:** someone who has never seen a terminal switches the answer
model, changes how many results appear and turns off the smarter ranking —
using only the GUI, without encountering an environment variable name.

- [x] **S11.1** Settings file `settings.toml` in `ENGRAM_HOME`: atomic write,
      `0600` when it holds secrets, `schema_version` for migrations.
- [x] **S11.2** Settings schema in code: type, default, range, group, level
      (`simple` / `advanced`), `restart_required`, human label, one-sentence
      help. One registry is the only source of truth for CLI, API and GUI.
- [x] **S11.3** Precedence: defaults < `settings.toml` < environment. A value
      set by the environment is shown as locked, with a plain reason
      ("fixed by your administrator" / "set when the app was started").
- [x] **S11.4** `engram config list|get|set|unset|export|import`; output
      prints the human label and the technical name together.
- [x] **S11.5** Validation with human messages: "Results per page must be
      between 1 and 50", never a traceback or a regex.
- [x] **S11.6** Hot reload for safe settings (theme, result count, digest
      time); a clear "restart needed" banner for the rest.
- [x] **S11.7** Settings page, **simple mode**: ten everyday choices in plain
      words — theme, text size, results per page, answer model, answer length,
      smarter ranking on/off, auto-index on/off, where notes live, daily
      digest on/off, language of answers.
- [x] **S11.8** Settings page, **advanced mode**: grouped (Appearance, Search,
      Answers, Notes and indexing, Memory, Privacy, Server), searchable,
      collapsed by default.
- [x] **S11.9** Every control carries label, help text, current default,
      "reset to default", and the technical name behind "What does this
      mean?" — never in the primary label.
- [x] **S11.10** Plain-language dictionary in `docs/gui.md`: ranking =
      "smarter ranking", embedding model = "how meaning is compared",
      BM25 = "exact word matching", chunk = "passage", index = "search data".
      A lint test fails the build if a banned term appears in primary copy.
- [x] **S11.11** Impact preview: "Changing this re-analyses 1 240 passages,
      about 40 seconds" before saving.
- [x] **S11.12** Dirty-state bar with Save and Discard; navigating away warns;
      no setting is applied silently.
- [x] **S11.13** Secrets: write-only fields, masked, reveal for 10 seconds,
      never returned by the API, never logged; "Test connection" with a 3 s
      timeout, mock server in tests, live check `[key]`.
- [x] **S11.14** Reindex from settings with live progress from S7.13.
- [x] **S11.15** Health panel in human words: "1 240 passages indexed · last
      updated 3 minutes ago · answers use a local model".
- [x] **S11.16** Export and import settings as a file; "reset everything" with
      confirmation and an automatic backup of the previous file.
- [x] **S11.17** Settings are keyboard-reachable, labelled for screen readers,
      and validation errors are announced.
- [x] **S11.18** Every change is written to the event log (S4.1): what
      changed, when, from which surface.

---

## S12 — Offline, mobile, polish

**Goal:** usable on a phone, honest about what offline means.

**Exit criterion:** installable over HTTPS or localhost; the shell loads
offline; ten recorded usability tasks pass.

- [x] **S12.1** Service worker via `vite-plugin-pwa` behind `ENGRAM_PWA`,
      HTTPS or localhost only; versioned precache with a tested upgrade path.
- [x] **S12.2** `manifest.webmanifest` and icons generated by the plugin
      (192/512/maskable).
- [x] **S12.3** Offline **reading** of the last opened notes (IndexedDB) —
      named as reading, not search.
- [x] **S12.4** Offline capture queue: write while offline, flush on
      reconnect, dedupe by hash.
- [x] **S12.5** Responsive layout: bottom navigation, sidebar sheet, 100dvh,
      safe-area insets.
- [x] **S12.6** Touch targets ≥ 44 px; no hover-only affordances.
- [x] **S12.7** Share target: accept text/link from the phone share sheet
      (form/multipart, not JSON).
- [x] **S12.8** Install prompt UX and installed state.
- [x] **S12.9** Polish pass: 10 recorded tasks — first capture < 60 s, open
      note < 1 s, keyboard-only ask, change a setting without help, 390 px
      usable, no dead ends, no unstyled state. Fix what fails.
- [x] **S12.10** Sync status per note — `synced` / `pending` / `conflict` /
      `failed` — as a visible badge, with a resolution panel (keep mine, keep
      theirs, keep both). No silent overwrite. Verify: edit the same note from
      two devices offline, reconnect, and the conflict is visible.

---

## S13 — Ops and release

**Goal:** safe to leave running and to hand to someone else.

**Exit criterion:** non-root container, request boundary enforced, backup
restores, and a fresh clone reaches a working UI in one command.

- [x] **S13.1** Request boundary: `Host`/`Origin` allowlist, CSRF token for
      state-changing calls, body-size cap, `Content-Security-Policy:
      default-src 'self'`, `Referrer-Policy: no-referrer`. Tests: forged
      Origin rejected, oversized body rejected, cross-origin POST cannot
      spend tokens.
- [x] **S13.2** Rate limiting with a trusted-proxy allowlist (behind the
      tunnel every request is 127.0.0.1); 429 with retry-after.
- [x] **S13.3** Per-query model budget: cap rewrite + rerank + answer calls;
      request quota instead of a price-based guard.
- [x] **S13.4** `GET /healthz` and `GET /readyz` (index present, model
      reachable if configured).
- [x] **S13.5** `engram backup`: vault + `manifest.json` of SHA-256 per file;
      index excluded or copied with `Connection.backup()` after a WAL
      checkpoint. `engram restore` verifies the manifest and rebuilds.
- [x] **S13.6** Docker: multi-stage (`node:22` builds `web/dist`, then
      `python:3.12-slim` installs the package), non-root user, healthcheck,
      pinned base digests.
- [x] **S13.7** Release flow: tag → changelog section → wheel + image.
- [x] **S13.8** `docs/user-guide.md` and `docs/troubleshooting.md` (only
      failures we actually reproduced).
- [x] **S13.9** Demo script pins `ENGRAM_EMBED=hash`: seed, ingest, open UI,
      three scripted queries.
- [x] **S13.10** `docs/privacy.md`: enumerated egress flows (model endpoints,
      URL fetch, Telegram, voice), what is logged, what is never sent.
- [x] **S13.11** TLS note: plain HTTP in-process, TLS at the tunnel or proxy;
      PWA requires HTTPS.
- [x] **S13.12** Serve attachments through an authenticated route:
      content-type allowlist, `Content-Disposition`, never inline SVG or HTML
      (XSS), cache headers.
- [x] **S13.13** Export: whole vault as a zip, one note to md/html, an answer
      or digest to md; CLI and GUI.
- [x] **S13.14** Model call audit: every call records model, token counts,
      latency, prompt hash and purpose; a usage panel in settings shows spend
      per day and per feature. No prompt text or note text in the audit log.

---

## S14 — Reading and review

**Goal:** close the loop between "found something" and "remember it" inside
the product. This is the slice that makes engram a reading system, not just a
storage system.

**Exit criterion:** save a URL, read it in a clean view, highlight a passage,
turn the highlight into a linked note, and meet it again in the scheduled
review — without leaving the app. A PDF gets the same treatment. Every
highlight keeps an anchor to its exact source.

- [x] **S14.1** Saved-item model: a note in `reading/` with frontmatter
      `url, title, author, saved, status: unread|reading|done`. No new storage
      layer — a folder plus typed properties (S9.11).
- [x] **S14.2** Reader view: article extraction, sanitising, 65-character
      measure, comfortable line height, reading progress, `j`/`k` scrolling.
- [x] **S14.3** Offline copy: the extracted text is stored in the note, so
      the original page can disappear without losing what was read.
- [x] **S14.4** Highlight model: `highlights(id, note_id, start, end, quote,
      comment, color, created)` — offsets **and** the quoted text.
- [x] **S14.5** Re-anchoring: after an edit, find the quote near the stored
      offset; if ambiguous, mark the highlight `orphaned` and keep it visible
      rather than deleting it.
- [x] **S14.6** Creating a highlight: select text, press `h`, optionally add
      a comment; works with keyboard only.
- [x] **S14.7** Highlight → note: one action creates a note containing the
      quote, the source link and the comment, with backlinks in both
      directions.
- [x] **S14.8** Highlight browser: all highlights grouped by source, by tag
      and by date; searchable.
- [x] **S14.9** PDF reader: text layer, selection, highlights stored as page
      plus normalised rectangles so they survive zoom.
- [x] **S14.10** PDF performance: first three pages eagerly, the rest on
      scroll; a 200-page file opens in under 1.5 s.
- [x] **S14.11** Highlights are indexed: each one is searchable with its
      source path and comment, and participates in the eval corpus.
- [x] **S14.12** Review schedule: intervals 1, 3, 7, 21, 60 days;
      "remembered" advances, "forgot" resets to one day, "later" snoozes.
- [x] **S14.13** Review UI: one card at a time, keys `1`/`2`/`3`, visible
      progress, skip without penalty.
- [x] **S14.14** Bounded queue: at most N due cards per day (default 20) and
      no backlog shaming — an overdue pile is capped, not displayed as debt.
- [x] **S14.15** Digest integration: due reviews appear as one section
      (S6.11), never as a separate app.
- [x] **S14.16** Export a highlight as a markdown block quote with its source
      and date.
- [x] **S14.17** Reader privacy: no scripts, no remote images by default, no
      third-party requests; the reading view works with the network off.
- [x] **S14.18** Accessibility: highlights are focusable, a screen reader
      reads quote then comment, review actions are keyboard-only.
- [x] **S14.19** Tests: anchoring survives edits before, inside and after the
      quote; PDF page/rect mapping; interval maths; dates across DST.
- [x] **S14.20** Nothing is deleted: archiving hides, highlights of a deleted
      source survive as orphans with their quoted text.
- [x] **S14.21** Import Readwise highlights (CSV/JSON): source, quote, note
      and date, deduplicated by quote hash; the source note is created when
      missing. A migration path for people already reading elsewhere.

---

## Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Real corpus never arrives | tuning on demo data | S1.10 keeps a real set separate; never claim numbers measured on examples |
| Ingest is one long transaction | one bad file aborts a run; reindex blocks the server | per-file commits, job state (S7.13), ingest lock |
| SQLite single writer | "database is locked" under load | one writer queue, WAL, bounded retries |
| Cost blow-up per query | surprise bills | S13.3 call caps, surfaced in settings |
| Silent model drift | confidently wrong results | S2.11 fingerprint check in search |
| External edits race | lost writes | sha preconditions (S9.0), revisions (S5.4), trash (S5.6) |
| Answer unfaithful | wrong citations | S1.11 contract tests, feedback loop S8.15, verifier S8.16 |
| Prompt injection from ingested content | the model follows instructions found in a clipped page | S2.14 delimiters + S1.12 canaries; no tool calls from retrieved text (ADR-0009) |
| Service-worker staleness | stale UI after deploy | versioned cache, tested upgrade (S12.1) |
| Graph freezes the UI | unusable on big vaults | capped static layout, kill switch (S9.7–S9.8) |
| Over-engineering | plan never finishes | out-of-scope list, kill switches, M1 must stay usable |
| Settings sprawl | 60 knobs nobody understands | simple/advanced split, plain labels, good defaults, one registry (S11), glossary lint (S11.10) |
| Reading pipeline becomes a browser | scope creep into tabs, extensions, sync of reading position | hard scope: read, highlight, review only (S14); no extension in v1 |
| Proposal noise | users stop reviewing and the queue rots | rank by evidence, cap per day, remember rejections (S5.10) |
| Two toolchains | setup and CI complexity, drift between Python and TS types | one scaffold (S0.17), `scripts/check` runs both, S7.16 makes a backend rename break CI |

## Out of scope

- Native mobile apps (the PWA covers mobile).
- Real-time multi-user collaboration.
- Training or fine-tuning models.
- Handwriting OCR and video understanding.
- Enterprise SSO, RBAC, audit logs.
- A custom sync protocol (git + sha is enough).
- Prometheus metrics (health and logs are enough for one user).

## Backlog (acknowledged, not scheduled)

Gaps found while re-reading the plan. None of them blocks M1; each is a real
improvement.

- **Browser clipper** — a bookmarklet that saves the selected passage with its
  URL in one click. Cheapest high-value capture after the phone.
- **Group results by note** — three passages from one note are one result, not
  three.
- **"Why this matched"** in the GUI — `--explain` exists only in the CLI.
- **Typed properties** — status, due date, person, beyond free-form tags.
- **Daily-note hotkey** — open today's note and start writing in one step.
- **App-level undo** — today only bulk actions have it.
- **Multiple vaults** — personal and work, without running two servers.
- **Email ingestion** — IMAP into `inbox/`.
- **Log rotation** — logs grow without bound on a long-running instance.
- **LICENSE file** — absent; matters the moment the repo is shared.

## External inputs

| Item | Needed for | Blocks |
|---|---|---|
| Your real vault (a month of notes) | tuning S2–S6 | tuning only |
| 50 real questions | S1.10 | the real baseline, not CI |
| Telegram bot token | S3.7, S6.8 live checks | the live check |
| An embedding + chat endpoint | S2, S8, S10 live checks | the live checks |
| A domain (optional) | S12.1, S13.11 | nothing |

## Review log

### Pass 1 — self-review

1. No JS testing story → added a JS test strategy in `tests/js/` (later
   replaced by Vitest in `web/`; see pass 3), CI job (S0.17, S7.15).
2. No first-run experience → S10.10.
3. Recency duplicated decay → replaced with a performance budget.
4. No kill switches → S0.15.
5. SSE underspecified → S8.4, S8.5.
6. Graph had no data contract → S6.5, S9.7.
7. No mobile capture → S12.7.
8. No privacy or TLS statement → S13.10, S13.11.

### Pass 2 — independent review

Accepted (blockers): eval was self-fulfilling (S1.0, S1.2, S1.9); baseline was
not reproducible (S1.5, S1.6); **the index never forgot deleted notes** — a
real defect in `api.ingest` (S2.1); filters depended on later work (S2.0,
S2.8); static serving rejected subdirectories and package-data omitted
`components/` (S0.16); markdown sanitising had no decision (S0.9, S9.1); SSE
could not authenticate with `EventSource` (S8.4); writes were not indexed and
watchers were separate processes (S3.6, S5.7, S10.4); there was no editor
(S9.0); dependencies did not match the plan (`pyyaml`, `mypy`, missing `eval`
command); PWA needs a secure context (S12.1); byte-for-byte DB backup was
impossible (S13.5); digest inputs did not exist (S6.1); no browser security
boundary (S13.1).

Accepted (cuts): Telegram **kept** — see override below; bookmark import →
replaced by a folder importer (S3.4); clipboard capture, consolidation report,
force-directed graph at 5k nodes, resizable split, offline search, Prometheus,
mandatory custom elements, index backup — all cut.

Accepted (bug found in current code): `api.ingest` leaves deleted, emptied and
renamed notes in the index. Fixed under S2.1, before any tuning work.

Override: **Telegram stays** (S3.7, S6.8). The constraint that banned it was
mine and was too strict — it existed to keep providers swappable, not to ban a
transport. The adapter is built with a fake transport and its live check is
marked `[key]`, which satisfies the buildability rule.

Renumbered: 12 → 13 slices; memory split into S4 (events, entities, timeline)
and S5 (links, revisions, contradictions); resurfacing moved to S6.

### Pass 3 — frontend toolchain decision

The 5 000-line trigger was judged certain, not hypothetical, so the decision
moved forward: **TypeScript from the start**.

- ADR-0004 (no SPA) is superseded by **ADR-0005** (TypeScript SPA with a
  build). The old ADR is kept with a pointer, not deleted.
- Stack: **Vite + TypeScript + Preact + signals**. React rejected for weight,
  Lit for JSX familiarity, JSDoc-only for ergonomics at this size.
- `web/dist/` is built in CI and shipped inside the wheel; **never committed**.
  `pip install` still needs no Node. Cloning and running from source needs one
  `npm ci && npm run build`.
- S0 gains the `web/` scaffold, the build task and typecheck in CI (S0.17,
  S0.19). S7 is rewritten for Preact components and signals. S11 uses
  `vite-plugin-pwa`. S13.6 becomes a multi-stage Docker build.
- Effort: +3 sessions (S0, S7, S11, S12 revised).

### Pass 4 — configuration and plain language

The plan had settings as a **read-only view**, which contradicts the product
requirement: as much as possible must be configurable, including from the
GUI, in words a non-technical person understands.

- Added **S11 — Settings and configuration** as its own slice (19 items):
  one registry, three sources (`defaults < settings.toml < environment`),
  GUI writes the file, secrets write-only, impact preview, dirty-state bar,
  human validation messages.
- Added **ADR-0008** for the configuration model; ADR-0008 also carries the
  rule that technical names never appear in primary labels.
- Added principle 6: **plain language first**, with a glossary and a lint
  test that fails the build if "embedding", "BM25" or "chunk" leaks into
  primary copy (S11.10).
- Slice count 13 → **14**: offline/mobile became S12, ops became S13.
- S10 narrowed to capture only; settings moved out entirely.
- Added the "settings sprawl" risk: a simple/advanced split and defaults good
  enough that most people never open advanced.

### Pass 5 — what the product still lacked

Re-read the whole plan against "what would this be missing in daily use" and
found six holes worth closing before release:

1. **Prompt injection.** The vault now ingests foreign content; nothing
   treated it as untrusted. Added S2.14 (delimited blocks, nonce, no tool
   calls derived from content) and S1.12 (canaries + adversarial fixtures),
   plus **ADR-0009**.
2. **Link integrity.** Renaming a note silently broke every `[[link]]` to it.
   Added S5.8.
3. **Attachments.** Images in notes had nowhere to live and no safe way to be
   served. Added S10.8 and S13.12 (never inline SVG/HTML).
4. **Export.** Backup is not sharing. Added S13.13.
5. **Saved searches.** The base only answered when asked. Added S6.10.
6. **Faithfulness.** Citations existed; nothing checked that a sentence is
   supported by its citation. Added S8.16.

Everything else found in that pass went to **Backlog**, unscheduled, rather
than being smuggled into slices.

### Pass 6 — competitive analysis (2026)

Studied the category rather than guessing: Obsidian, Logseq, Reflect,
Capacities, Tana, Heptabase, Mem, Notion AI, NotebookLM, Readwise Reader,
Granola, Windows Recall, Fabric, Sentra, the memory layers (Mem0/Zep/Letta)
and the local-first sync debate (Yjs/Automerge).

What the market actually looks like:

1. **The centre of gravity moved from "you write, AI searches" to "AI
   assembles, you approve"** — Tana proposals, Mem auto-organization, Fabric
   self-writing docs. We had contradictions and revisions but no approval
   loop. Added **S5.10** and **ADR-0010**.
2. **Ambient capture is the theme of the year** — Granola, Recall, Fabric,
   Sentra all capture as a by-product of work. Full screen capture is a
   different product with a different privacy story. We take the buildable
   part: **S3.9** meeting and audio import.
3. **Read-later → highlight → review is a closed loop we did not have.**
   Readwise is built entirely on it. Added a whole slice, **S14**.
4. **Typed objects are core, not a nice-to-have** — Tana supertags,
   Capacities objects. Promoted typed properties from backlog to **S9.11**.
5. **Local-first UX expects an explicit sync state** — `synced / pending /
   conflict / failed`, with a visible resolution, not only a 409. Added
   **S12.10**.
6. **Deliberately not copied:** whiteboards (Heptabase), audio overviews
   (NotebookLM), team collaboration (Notion/Sentra), ambient screen capture
   (privacy and OS-level work), CRDT sync (most products do not need it; git
   plus sha preconditions stays).

Slices: 14 → **15**. Caveat: this is an analysis of public vendor pages and
roundups, not a hands-on benchmark.

### Pass 7 — second competitive pass (different segment)

The first pass covered consumer PKM and ambient capture. This one covered
self-hosted (Khoj), enterprise (Glean, Perplexity Spaces, Dust), research
(Elicit, SciSpace, Consensus) and code context engines (Sourcegraph, Augment,
Cursor).

Two genuinely new findings:

1. **Exhaustiveness is a mode, not a ranking.** Sourcegraph sells "every
   match, exact totals" for the question "where is this mentioned", which is
   different from "find the best passage". We only had ranked top-k. Added
   **S2.15**.
2. **Structured extraction** (Elicit/SciSpace): not an answer but a table with
   line-level citations. Added **S8.17**.

Also added: scheduled research beyond alerts (**S6.12**), model-call audit
and spend (**S13.14**), Readwise highlight import (**S14.21**).

Deliberately not added: perpetual connectors (Slack/Notion/Drive), reference
management/BibTeX, web search blended with private notes. First two are
infrastructure or a different product; the third blurs what the vault is for.

Note on process: the first pass produced six additions, this one five, the
next would produce one or two. Planning has hit diminishing returns; the
remaining risk is building too little, not planning too little.
