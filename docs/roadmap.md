# Roadmap

The plan to take engram from "works on my machine" to a second brain that is
actually used every day — backend and GUI.

- **Status:** approved for build
- **Slices:** 13
- **Frontend:** TypeScript + Vite + Preact + signals (ADR-0005)
- **Reviews:** self-review + independent review + TS decision (see Review log)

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
| S10 | GUI capture and settings | S7, S3 | 2 | ● |
| S11 | Offline, mobile, polish | S7, S8 | 3 | ● |
| S12 | Ops and release | all | 3 | |

**13 slices.** A usable product exists at the end of S8. Everything after
that is what makes it a second brain rather than a search box.

## Milestones

| Milestone | Slices | What you can do |
|---|---|---|
| **M1 — Useful** | S0, S1, S2, S7, S8 | Fast keyboard-first search and streaming answers with a real quality gate |
| **M2 — Habit** | S3, S10 | Capture from phone, browser and desktop; drop files in the UI |
| **M3 — Second brain** | S4, S5, S6, S9 | Memory over time, links, revisions, resurfacing, editing |
| **M4 — Product** | S11, S12 | Offline, installable, safe to leave running |

---

## S0 — Foundations

**Goal:** the repo can take daily work without friction.

**Exit criterion:** `python -m engram doctor` reports a healthy environment on
Windows and Linux; CI is green on three Python versions and two OSes; a
single script reproduces CI locally.

- [ ] **S0.1** `engram doctor`: python version, vault writability, index path,
      embedder reachability, stored vs configured model, token and model state.
- [ ] **S0.2** Structured logging: `--verbose`, logs to stderr, no `print()`
      in library code.
- [ ] **S0.3** `core/errors.py`: `ConfigError`, `ModelUnavailable`,
      `IndexStale`, `VaultMissing`, `Conflict` — one user-facing sentence each.
- [ ] **S0.4** `pyproject`: ruff and mypy config; `dev` extra gains `pytest`,
      `ruff`, `mypy`.
- [ ] **S0.5** CI matrix: Python 3.11/3.12/3.13 on Ubuntu and Windows.
- [ ] **S0.6** CI jobs: ruff, mypy (non-strict), Python tests, `npm ci`,
      `npm run typecheck`, `npm run test`, `npm run build`, docker build.
- [ ] **S0.7** ADR-0005: TypeScript SPA with a build step; supersedes ADR-0004.
- [ ] **S0.8** ADR-0006: sync is git + sha preconditions, no custom CRDT.
- [ ] **S0.9** ADR-0007: markdown rendering and sanitising strategy.
- [ ] **S0.10** ADR-0001 amended: migrations are allowed for non-derived
      tables; derived tables are still rebuild-only.
- [ ] **S0.11** `docs/roadmap.md` linked from README; issue templates with
      slice labels.
- [ ] **S0.12** `scripts/check.ps1` and `scripts/check.sh`: everything CI runs.
- [ ] **S0.13** Migrations: `meta.schema_version`, ordered statements in
      `store/migrations/`, applied on connect, tested forward-only.
- [ ] **S0.14** Kill switches: `ENGRAM_RERANK=off`, `ENGRAM_MEMORY=off`,
      `ENGRAM_GRAPH=off`, `ENGRAM_PWA=off`, documented with defaults.
- [ ] **S0.15** Static serving fixed: `_static` serves any path under
      `web/dist` recursively; MIME types for `.webmanifest`, `.json`, `.js`,
      `.css`, `.svg`, `.png`, `.woff2`; `package-data` includes `dist/**`.
      Verify: after `pip install .`, `GET /assets/<hashed>.js`,
      `/manifest.webmanifest` and `/icons/icon-192.png` all return 200.
- [ ] **S0.16** `web/` scaffold: `package.json` (Vite, TypeScript, Preact,
      signals, Vitest), strict `tsconfig.json`, `vite.config.ts` with a dev
      proxy to `:7843`, one passing Vitest test, empty app.
- [ ] **S0.17** `engram --version` prints version and git sha.
- [ ] **S0.18** `npm run build` emits `web/dist/`; the Python package ships it
      as data; a test asserts the built wheel contains `dist/index.html`.

---

## S1 — Evaluation harness

**Goal:** a number that can actually fail.

**Exit criterion:** `engram eval` prints recall@5, MRR and nDCG@10 over a
checked-in corpus of ≥30 notes with recall ≤ 0.90, refuses to compare across
model or corpus changes, and CI fails on a regression larger than 2 points.

- [ ] **S1.0** Checked-in synthetic corpus `eval/corpus/`: ≥30 notes, ≥300
      chunks, deterministic content, ≥20 distinct expected files.
- [ ] **S1.1** Question schema: `q`, `expect`, optional `must_contain`,
      `tags`, `notes`. YAML, parsed with the declared `pyyaml`.
- [ ] **S1.2** 50 questions over `eval/corpus`, spread across ≥20 files, with
      a baseline that is not saturated (recall@5 ≤ 0.90).
- [ ] **S1.3** `core/metrics.py`: recall@k, MRR, nDCG@k — pure, unit-tested
      against hand-computed values.
- [ ] **S1.4** `engram eval` subcommand: per-question table, summary, `--json`.
- [ ] **S1.5** Baseline records `embed_backend`, `embed_model`, `embed_dim`,
      `corpus_sha256`, `chunk_size`, `pool`, `k`, `git_sha`; comparison is
      refused when any differ.
- [ ] **S1.6** `eval/baseline.json` committed from a pinned
      `ENGRAM_EMBED=hash ENGRAM_EMBED_DIM=256` run.
- [ ] **S1.7** Failure diff: for each miss, show what was retrieved instead.
- [ ] **S1.8** `--tag` filter for subsets (`code`, `dates`, `names`).
- [ ] **S1.9** CI job: ingest the corpus, run `engram eval --baseline`, fail on
      regression. Never uses an API embedder.
- [ ] **S1.10** `eval/questions.real.yaml` **[key]** with its own baseline,
      never gating CI.
- [ ] **S1.11** Answer contract tests: refusal on empty context, citation
      numbers present, no claim without a source marker. Uses a fake LLM.

---

## S2 — Retrieval v2 and index reconciliation

**Goal:** the right chunk lands in the top 5, and the index matches the vault.

**Exit criterion:** recall@5 improves over baseline; deleting, emptying or
renaming a note leaves the index consistent after one `engram ingest`.

- [ ] **S2.0** Frontmatter parser (`parse/frontmatter.py`) with `tags` and
      `created`; `tags` table and `created` column indexed during ingest.
- [x] **S2.1** **Reconcile the index with the vault** — currently missing and
      wrong: deleted notes stay searchable, emptied notes keep chunks,
      renames duplicate. Delete files/chunks/FTS/vectors for vanished paths,
      drop chunks for empty files, treat same-sha different-path as a rename.
      Verify: delete → 0 hits; empty → 0 chunks; rename → exactly one row.
- [ ] **S2.2** Pluggable reranker `providers/rerank.py`: `off`,
      `cross-encoder` (`[local]`), `llm` (listwise). Ships with a fake
      provider used by tests; live check `[key]`.
- [ ] **S2.3** Query rewriting `core/query.py`: rule-based variants by
      default, LLM variants behind a flag with a determinism policy
      (temperature 0, cached by question hash) and a fake for tests.
- [ ] **S2.4** Multi-query retrieval: run variants, fuse with RRF.
- [ ] **S2.5** Alias map `config/aliases.toml` (stdlib `tomllib`) for
      codenames, abbreviations and typos.
- [ ] **S2.6** Chunking v2: never split inside a fenced code block; keep list
      items whole; measure characters, not tokens.
- [ ] **S2.7** Near-duplicate handling at **query time** only: 64-bit simhash
      stored per chunk, suppress duplicates within Hamming 3 after fusion.
      Never delete source content. Verify: original stays retrievable.
- [ ] **S2.8** Filters `path:`, `tag:`, `after:`, `before:` applied **before**
      each retriever's top-k, not after fusion. Verify with a corpus fixture.
- [ ] **S2.9** `engram find --explain`: vector rank, BM25 rank, fused score,
      rerank score per hit.
- [ ] **S2.10** Retrieval benchmark `scripts/bench.py`: 10k generated chunks,
      4-core/16 GB reference, warm cache, `ENGRAM_EMBED=hash`; reports
      embedding, search and rerank latency separately; p95 < 150 ms excluding
      network.
- [ ] **S2.11** Store the embed model fingerprint and verify it in **search**
      as well as ingest; a same-dimension model swap must fail loudly.
- [ ] **S2.12** `docs/retrieval.md` updated with measured numbers.
- [ ] **S2.13** Relevance floor: a query that matches nothing must return
      nothing, not the least-bad chunk. Per-backend default, tuned on the eval
      corpus, configurable with `ENGRAM_MIN_SCORE`. Verify: a nonsense query
      over the example vault returns zero hits.

---

## S3 — Capture

**Goal:** writing into the vault is cheaper than not writing.

**Exit criterion:** a pasted URL, a dropped file and a phone share produce
indexed notes without touching the terminal.

- [ ] **S3.1** `engram add`: stdin, file or `--url`; writes to `inbox/` with
      frontmatter (`created`, `source`, `tags`).
- [ ] **S3.2** URL fetch with SSRF guards: http/https only, block private,
      loopback and link-local hosts, 2 MB and 10 s caps, redirect limit.
- [ ] **S3.3** Content-hash dedupe: identical content is never written twice.
- [ ] **S3.4** Folder importer: Obsidian/Notion/Evernote exports, preserving
      relative paths, tags and wikilinks.
- [ ] **S3.5** `engram watch` for headless use, debounce, incremental ingest,
      `--once` for tests.
- [ ] **S3.6** Watcher also runs inside `engram serve` (single process), with
      one ingest lock shared with manual reindex.
- [ ] **S3.7** Telegram adapter: long polling over `urllib`, text and links.
      Transport abstraction with a fake; live check `[key]`.
- [ ] **S3.8** `engram triage`: list `inbox/` items not yet moved or tagged.

---

## S4 — Memory: events, entities, timeline

**Goal:** the system knows when something was said and about what.

**Exit criterion:** `engram memory --entity "Kafka"` prints a chronological
timeline with sources, and salience affects ranking measurably.

- [ ] **S4.1** `events` table (`id, ts, kind, ref, payload`); migrations.
- [ ] **S4.2** Ingest emits `note.added`, `note.updated`, `note.deleted` with
      a short diff summary.
- [ ] **S4.3** Deterministic entity extraction (frontmatter tags, capitalised
      phrases, known aliases) so the feature works with no model.
- [ ] **S4.4** LLM entity extraction behind `ENGRAM_MEMORY`, with a fixture
      and a precision target of 0.8 on 20 labelled notes.
- [ ] **S4.5** `entities`, `mentions` tables; `engram entities --rebuild`.
- [ ] **S4.6** `engram memory --entity X`: timeline with sources and dates.
- [ ] **S4.7** Salience: recency × mention count × explicit pin, stored, not
      recomputed per query. Verify with an eval delta.
- [ ] **S4.8** `docs/memory.md`: the data model and what "memory" means here.

---

## S5 — Memory: links, revisions, contradictions

**Goal:** the graph of notes and the history of claims.

**Exit criterion:** backlinks resolve, a note has restorable revisions, and
contradictions are flagged with both sources.

- [ ] **S5.1** `links(src, dst, anchor, alias)` table populated during ingest.
- [ ] **S5.2** Wikilink parser `core/links.py`: `[[note]]`, `[[note|alias]]`,
      `[[note#heading]]`; unit-tested.
- [ ] **S5.3** Backlinks and forward links queries, exposed via `GET /api/links`.
- [ ] **S5.4** Revision snapshots on ingest (`revisions` table, sha + content,
      keep last N); `engram restore <note>@<rev>`.
- [ ] **S5.5** Contradiction detection: same entity, opposing claims.
      Fixture of 10 labelled pairs; precision target 0.8; both sources shown.
- [ ] **S5.6** `.engram-trash/` for deletions, excluded from ingest, with
      restore.
- [ ] **S5.7** Single write path `api.write_note(...)` used by GUI, MCP and
      CLI: writes, indexes, emits events, respects sha preconditions.

---

## S6 — Resurfacing

**Goal:** the base works without being asked.

**Exit criterion:** `engram digest` produces a dated note with at least five
useful items, and the GUI shows it as the home page.

- [ ] **S6.1** `queries` and `note_views` tables, written by `api.search` and
      `api.answer`; no browser storage required.
- [ ] **S6.2** `engram digest`: recent changes, notes tied to active projects,
      zero-result queries, "on this day", open tasks.
- [ ] **S6.3** "Active project" defined as a frontmatter `project:` value.
- [ ] **S6.4** Task extraction: open `- [ ]` items from recent notes, with
      source links.
- [ ] **S6.5** Related notes: chunk centroids plus shared entities, with a
      reason per suggestion; `GET /api/related?path=`.
- [ ] **S6.6** Serendipity: one note per day, de-prioritising recently viewed.
- [ ] **S6.7** Digest writes `notes/digest/YYYY-MM-DD.md`; digest inputs
      exclude `notes/digest/` so two consecutive digests never feed on each
      other.
- [ ] **S6.8** Optional delivery to Telegram **[key]**.
- [ ] **S6.9** GUI digest as the default route (depends on S7).

---

## S7 — GUI foundation

**Goal:** a shell that feels instant and is usable without a mouse.

**Exit criterion:** a clickable static prototype is accepted before code;
keyboard-only pass on every route; recorded Lighthouse and axe pass on a named
laptop and phone; page weight under 120 KB uncompressed.

**Design language (2026):** content-first, one accent, monospace for metadata,
8 pt spacing, motion 120–200 ms ease-out, dark mode first-class, no
decorative glassmorphism.

- [ ] **S7.0** Static design prototype (`docs/prototype/`): search, note,
      capture, digest at 1280 px and 390 px. Accepted before S7.1.
- [ ] **S7.1** `web/src/` scaffold: `main.tsx`, `router.ts`, `store.ts`,
      `api/client.ts`, `views/*.tsx`, `components/*.tsx`, `styles/*.css`;
      routes are Preact components. (Package scaffold itself is S0.16.)
- [ ] **S7.2** Design tokens: colour, spacing, type, radius, shadow, motion —
      one file, documented in `docs/gui.md`.
- [ ] **S7.3** Contrast-safe palette: amber `#E0A33E` is a fill/icon colour
      only; add `--accent-text` (darker) for text on paper. Token contrast
      test computes ratios for every pair.
- [ ] **S7.4** Dark mode via `prefers-color-scheme` plus a persisted toggle;
      both themes pass 4.5:1.
- [ ] **S7.5** App shell: header (search), sidebar (routes, collections),
      main, status bar (index, model, latency).
- [ ] **S7.6** Router with shareable URLs: `/search?q=`, `/note?path=`,
      `/digest`, `/graph`, `/settings` (history API, not hash).
- [ ] **S7.7** Store with `@preact/signals`: derived signals for results,
      streaming text and graph selection; unit-tested with Vitest.
- [ ] **S7.8** Command palette (Ctrl/Cmd+K): fuzzy match, search, jump to
      note, reindex, toggle theme, open settings.
- [ ] **S7.9** Keyboard map: `/` focus, `j`/`k` move, `Enter` open, `Esc`
      close, `g d` digest, `?` help overlay.
- [ ] **S7.10** Accessibility: skip link, focus trap, visible rings, ARIA,
      `prefers-reduced-motion`.
- [ ] **S7.11** States for every view: empty, skeleton, error with retry,
      "not permitted".
- [ ] **S7.12** Toasts for background operations, with undo where cheap.
- [ ] **S7.13** Job model: `POST /api/jobs/reindex`, `GET /api/jobs/{id}`;
      used by palette and settings; single-writer lock.
- [ ] **S7.14** Performance: Vite build report captured in CI with a gzip
      budget (JS ≤ 150 KB gzip, CSS ≤ 20 KB); recorded manual Lighthouse and
      axe runs stored in `docs/gui.md`.
- [ ] **S7.15** Vitest suites for router parsing, fuzzy match, query parser
      and formatters.
- [ ] **S7.16** API type contract: `web/src/api/types.ts` mirrors the Python
      routes; a Python test asserts the field names of every `/api/*`
      response against those types, so a backend rename breaks CI.

---

## S8 — GUI search and answer

**Goal:** ask, read, verify — without leaving the page.

**Exit criterion:** results appear in under 150 ms locally; answers stream
over `fetch` with the token; every citation opens its exact passage.

- [ ] **S8.1** Instant search with 120 ms debounce and `AbortController`.
- [ ] **S8.2** Result card: breadcrumb, heading, snippet with matched terms
      highlighted via safe DOM APIs (never `innerHTML` from content).
- [ ] **S8.3** Filter chips bound to the query syntax.
- [ ] **S8.4** Streaming via `fetch()` + `ReadableStream` — **not**
      `EventSource`, which cannot send Basic auth. Heartbeat, `no-cache`,
      `X-Accel-Buffering: no`; works with `ENGRAM_TOKEN` set.
- [ ] **S8.5** Concurrency cap on streams and a write timeout; other requests
      keep working (no thread-pool claim).
- [ ] **S8.6** Chunk anchors: store `start_offset`/`end_offset` per chunk,
      render `id="chunk-<id>"`; citation opens and highlights the exact
      passage even when headings repeat.
- [ ] **S8.7** Fixed source panel beside the answer (no resizable divider).
- [ ] **S8.8** Distinct states: no results ≠ no answer ≠ model unavailable.
- [ ] **S8.9** Copy answer with citations as markdown.
- [ ] **S8.10** Save answer as a note through `POST /api/notes`.
- [ ] **S8.11** Query history and recent notes in the palette.
- [ ] **S8.12** `aria-live="polite"` on the answer; announce completion only.
- [ ] **S8.13** Multi-turn ask: follow-ups keep the prior sources and thread.
- [ ] **S8.14** Scoped ask: current note, current tag or selected results;
      sources stay inside the scope.
- [ ] **S8.15** Answer feedback ("useful / not useful") stored with sources;
      export creates a `questions.real.yaml` entry.

---

## S9 — GUI knowledge and editor

**Goal:** browse and edit the vault like a place.

**Exit criterion:** create, edit, rename and delete a note without data loss;
backlinks resolve; the graph stays interactive within its cap.

- [ ] **S9.0** Note editor: textarea + preview, autosave with `If-Match: sha`,
      409 conflict panel, create/rename/delete-to-trash, restore from trash.
      Verify: two tabs editing the same note — the second save conflicts and
      nothing is lost.
- [ ] **S9.1** Markdown rendering per ADR-0007 with XSS fixtures:
      `<img onerror>`, `[x](javascript:)`, raw `<script>`. Verify: no
      executable handler or javascript: link in the DOM.
- [ ] **S9.2** Note view: TOC, reading time, mtime, breadcrumbs.
- [ ] **S9.3** Backlinks panel from S5.1, with forward links.
- [ ] **S9.4** Tags browser: counts, filter page, editable tags.
- [ ] **S9.5** Annotations: select a passage, add a highlight or comment,
      shown as a backlink on the source note.
- [ ] **S9.6** Timeline grouped by month, filterable by tag (uses S2.0 dates).
- [ ] **S9.7** Link explorer: neighbourhood of a note as a text list plus a
      static capped graph (≤1 500 nodes, precomputed layout, no per-frame
      force simulation).
- [ ] **S9.8** Graph kill switch `ENGRAM_GRAPH=off`; graph is lazy-loaded.
- [ ] **S9.9** Bulk actions: multi-select tag, move, delete; undo restores
      exact prior state.
- [ ] **S9.10** "Open in Obsidian" deep link when the vault is an Obsidian
      vault; hidden otherwise.

---

## S10 — GUI capture and settings

**Goal:** no feature requires the terminal.

**Exit criterion:** a dragged file, a pasted URL and a spoken note all become
indexed notes from the browser alone.

- [ ] **S10.1** Global drop zone with per-file progress and per-file errors.
- [ ] **S10.2** Paste URL → add note, with progress state.
- [ ] **S10.3** Quick capture modal (Ctrl+Shift+N): text, tags → `inbox/`.
- [ ] **S10.4** `POST /api/notes` (path, content, tags, `If-Match`), used by
      quick capture, answer-save and MCP.
- [ ] **S10.5** `POST /api/upload`: allowlist, 10 MB cap, filename
      sanitising, path-traversal guard, multipart support.
- [ ] **S10.6** Settings: read-only view of vault, index, embedder, model,
      token state; stored vs configured model mismatch warning.
- [ ] **S10.7** Reindex from the UI with live progress from S7.13.
- [ ] **S10.8** Connection tests for embeddings and chat endpoints, with a
      mock HTTP server in tests and a 3 s timeout. Live check `[key]`.
- [ ] **S10.9** Voice capture in the browser: `MediaRecorder` →
      OpenAI-compatible `/audio/transcriptions` → inbox note. Mocked in tests,
      live check `[key]`.
- [ ] **S10.10** First-run onboarding: empty vault explains capture, offers
      drop/URL (now built), never a blank screen.

---

## S11 — Offline, mobile, polish

**Goal:** usable on a phone, honest about what offline means.

**Exit criterion:** installable over HTTPS or localhost; the shell loads
offline; ten recorded usability tasks pass.

- [ ] **S11.1** Service worker via `vite-plugin-pwa` behind `ENGRAM_PWA`,
      HTTPS or localhost only; versioned precache with a tested upgrade path.
- [ ] **S11.2** `manifest.webmanifest` and icons generated by the plugin
      (192/512/maskable).
- [ ] **S11.3** Offline **reading** of the last opened notes (IndexedDB) —
      named as reading, not search.
- [ ] **S11.4** Offline capture queue: write while offline, flush on
      reconnect, dedupe by hash.
- [ ] **S11.5** Responsive layout: bottom navigation, sidebar sheet, 100dvh,
      safe-area insets.
- [ ] **S11.6** Touch targets ≥ 44 px; no hover-only affordances.
- [ ] **S11.7** Share target: accept text/link from the phone share sheet
      (form/multipart, not JSON).
- [ ] **S11.8** Install prompt UX and installed state.
- [ ] **S11.9** Polish pass: 10 recorded tasks — first capture < 60 s, open
      note < 1 s, keyboard-only ask, 390 px usable, no dead ends, no
      unstyled state. Fix what fails.

---

## S12 — Ops and release

**Goal:** safe to leave running and to hand to someone else.

**Exit criterion:** non-root container, request boundary enforced, backup
restores, and a fresh clone reaches a working UI in one command.

- [ ] **S12.1** Request boundary: `Host`/`Origin` allowlist, CSRF token for
      state-changing calls, body-size cap, `Content-Security-Policy:
      default-src 'self'`, `Referrer-Policy: no-referrer`. Tests: forged
      Origin rejected, oversized body rejected, cross-origin POST cannot
      spend tokens.
- [ ] **S12.2** Rate limiting with a trusted-proxy allowlist (behind the
      tunnel every request is 127.0.0.1); 429 with retry-after.
- [ ] **S12.3** Per-query model budget: cap rewrite + rerank + answer calls;
      request quota instead of a price-based guard.
- [ ] **S12.4** `GET /healthz` and `GET /readyz` (index present, model
      reachable if configured).
- [ ] **S12.5** `engram backup`: vault + `manifest.json` of SHA-256 per file;
      index excluded or copied with `Connection.backup()` after a WAL
      checkpoint. `engram restore` verifies the manifest and rebuilds.
- [ ] **S12.6** Docker: multi-stage (`node:22` builds `web/dist`, then
      `python:3.12-slim` installs the package), non-root user, healthcheck,
      pinned base digests.
- [ ] **S12.7** Release flow: tag → changelog section → wheel + image.
- [ ] **S12.8** `docs/user-guide.md` and `docs/troubleshooting.md` (only
      failures we actually reproduced).
- [ ] **S12.9** Demo script pins `ENGRAM_EMBED=hash`: seed, ingest, open UI,
      three scripted queries.
- [ ] **S12.10** `docs/privacy.md`: enumerated egress flows (model endpoints,
      URL fetch, Telegram, voice), what is logged, what is never sent.
- [ ] **S12.11** TLS note: plain HTTP in-process, TLS at the tunnel or proxy;
      PWA requires HTTPS.

---

## Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Real corpus never arrives | tuning on demo data | S1.10 keeps a real set separate; never claim numbers measured on examples |
| Ingest is one long transaction | one bad file aborts a run; reindex blocks the server | per-file commits, job state (S7.13), ingest lock |
| SQLite single writer | "database is locked" under load | one writer queue, WAL, bounded retries |
| Cost blow-up per query | surprise bills | S12.3 call caps, surfaced in settings |
| Silent model drift | confidently wrong results | S2.11 fingerprint check in search |
| External edits race | lost writes | sha preconditions (S9.0), revisions (S5.4), trash (S5.6) |
| Answer unfaithful | wrong citations | S1.11 contract tests, feedback loop S8.15 |
| Service-worker staleness | stale UI after deploy | versioned cache, tested upgrade (S11.1) |
| Graph freezes the UI | unusable on big vaults | capped static layout, kill switch (S9.7–S9.8) |
| Over-engineering | plan never finishes | out-of-scope list, kill switches, M1 must stay usable |
| Two toolchains | setup and CI complexity, drift between Python and TS types | one scaffold (S0.16), `scripts/check` runs both, S7.16 makes a backend rename break CI |

## Out of scope

- Native mobile apps (the PWA covers mobile).
- Real-time multi-user collaboration.
- Training or fine-tuning models.
- Handwriting OCR and video understanding.
- Enterprise SSO, RBAC, audit logs.
- A custom sync protocol (git + sha is enough).
- Prometheus metrics (health and logs are enough for one user).

## External inputs

| Item | Needed for | Blocks |
|---|---|---|
| Your real vault (a month of notes) | tuning S2–S6 | tuning only |
| 50 real questions | S1.10 | the real baseline, not CI |
| Telegram bot token | S3.7, S6.8 live checks | the live check |
| An embedding + chat endpoint | S2, S8, S10 live checks | the live checks |
| A domain (optional) | S11.1, S12.11 | nothing |

## Review log

### Pass 1 — self-review

1. No JS testing story → added a JS test strategy in `tests/js/` (later
   replaced by Vitest in `web/`; see pass 3), CI job (S0.16, S7.15).
2. No first-run experience → S10.10.
3. Recency duplicated decay → replaced with a performance budget.
4. No kill switches → S0.14.
5. SSE underspecified → S8.4, S8.5.
6. Graph had no data contract → S6.5, S9.7.
7. No mobile capture → S11.7.
8. No privacy or TLS statement → S12.10, S12.11.

### Pass 2 — independent review

Accepted (blockers): eval was self-fulfilling (S1.0, S1.2, S1.9); baseline was
not reproducible (S1.5, S1.6); **the index never forgot deleted notes** — a
real defect in `api.ingest` (S2.1); filters depended on later work (S2.0,
S2.8); static serving rejected subdirectories and package-data omitted
`components/` (S0.15); markdown sanitising had no decision (S0.9, S9.1); SSE
could not authenticate with `EventSource` (S8.4); writes were not indexed and
watchers were separate processes (S3.6, S5.7, S10.4); there was no editor
(S9.0); dependencies did not match the plan (`pyyaml`, `mypy`, missing `eval`
command); PWA needs a secure context (S11.1); byte-for-byte DB backup was
impossible (S12.5); digest inputs did not exist (S6.1); no browser security
boundary (S12.1).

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
- S0 gains the `web/` scaffold, the build task and typecheck in CI (S0.16,
  S0.18). S7 is rewritten for Preact components and signals. S11 uses
  `vite-plugin-pwa`. S12.6 becomes a multi-stage Docker build.
- Effort: +3 sessions (S0, S7, S11, S12 revised).
