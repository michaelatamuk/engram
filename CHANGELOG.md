# Changelog

## 0.2.0 — Unreleased

0.2 removes the 0.1 compatibility layer. The vault format, CLI commands,
settings keys and canonical routes are unchanged; see
[`docs/migration-0.2.md`](docs/migration-0.2.md) for the renamed aliases.

- Search results are grouped by note. The GUI collapses multiple passages into
  one row with a passage count, shows why the lead matched (vector/BM25 ranks)
  and gives broader-query and filter hints when nothing is found. `/api/search`
  accepts `explain=1`, and the `Hit` contract carries `vector_rank`/`fts_rank`.
- History and trash are available in the web UI. A note sidebar panel lists
  revisions with restore; Settings lists trashed notes with restore. New routes:
  `GET /api/notes/history`, `POST /api/notes/restore`, `GET /api/trash` and
  `POST /api/trash/restore`.
- Saved searches are manageable in the GUI: create/update, remove, frequency,
  Run now, and a research result count. New routes: `GET/POST /api/saved`,
  `POST /api/saved/remove` and `POST /api/research`.
- Typed properties are editable in Settings: add/remove definitions, choose the
  type, optional scope and options, then save with a migration summary.
- Proposals are reviewable in Settings: generate merge/link proposals, accept or
  reject them, and run a contradiction check. New routes:
  `GET /api/proposals`, `POST /api/proposals/generate`,
  `POST /api/proposals/accept`, `POST /api/proposals/reject` and
  `GET /api/contradictions`.
- Entity memory is inspectable in Settings: list entities, open their mentions,
  and rebuild the memory index. New routes: `GET /api/entities`,
  `GET /api/memory` and `POST /api/entities/rebuild`.
- Imports and vault restore are available in Settings: Evernote `.enex`,
  Readwise CSV/JSON and a confirmed backup zip. New multipart routes:
  `POST /api/import` and `POST /api/restore`.
- Markdown folder import is available in Settings: choose a Notion/Logseq/
  Obsidian folder, set the target, and the tree is copied under the vault and
  reindexed. New route: `POST /api/import/tree`.
- Browser capture starts with a bookmarklet. Settings shows a draggable and
  copyable link; `/capture?url=...&text=...` opens the prefilled capture modal.
  A native extension can follow without changing the contract.
- Daily notes and templates are available. `Today` in the header opens
  `daily/<date>.md` once, the template supports `{{date}}` and `{{weekday}}`,
  and Settings edits the daily template. New routes: `GET /api/templates`,
  `GET /api/templates/content`, `POST /api/templates` and `POST /api/daily`.
- Vault health is visible in Settings: duplicates, missing/broken links,
  orphans and stale notes, with counts and links. New route: `GET /api/hygiene`.
  The report is read-only; accept/reject stays in Proposals.
- Notes have saved table views: filter, sort, selected columns and CSV export
  persist in the browser, so a view survives a reload.
- Notes also have board and calendar layouts. A saved view records its layout,
  board grouping property and calendar date property, and restores them.
- The calendar lists the date property value, not the file modification date.
- Wikilinks render as clickable note links. `[[note#Heading]]` and
  `[[note#^block]]` scroll to heading ids and `^block-id` anchors; `![[note]]`
  embeds the target note and a missing target keeps a quoted fallback; fenced
  and inline code are left alone.
- Renaming a note rewrites inbound wikilinks in place, preserving anchors,
  aliases and embeds.
- Note HTML export renders headings, lists, code, tables and wikilinks;
  raw HTML in a note is escaped.
- Duplicate `^block-id` anchors get a stable numeric suffix; the first one
  keeps the plain id.
- The README now says explicitly that markdown is the source of truth for
  notes, while attachments and PDFs are ordinary files beside the vault.
- `engram remember` writes a personal fact under `memory/`; `engram recall`
  searches it, `engram why` shows the path and revisions, and `engram forget`
  moves it to the trash. `--on MM-DD` adds an annual reminder, shown in the
  digest within seven days. The same controls are in Settings → Memory, with
  HTTP routes and a markdown frontmatter record. MCP `recall_memory` reads
  facts; `remember_memory` queues a memory proposal over HTTP. `--expires
  YYYY-MM-DD` hides a fact from recall and the digest, while `why` keeps it.
  Updating a fact records `valid_from` and the superseded revision SHA.
  `forget --reason` leaves a durable tombstone; `remember --revive` lifts it.
- Personal facts decay: each note stores `confirmed` and `confirmations`, and
  `strength` halves every 180 days. `engram recall --stale`,
  `GET /api/memory/stale` and Settings → Memory → Personal facts list facts
  untouched for a year; `engram confirm KEY` / `POST /api/memory/confirm`
  resets the clock. Settings can also find similar facts in the same scope and
  merge a duplicate into the one to keep; the dropped fact is trashed with a
  `merged into <key>` reason.
- Per-agent MCP tokens: `engram mcp token create/list/revoke` and Settings →
  Agent tokens, hashed at rest, `read`/`propose` scopes, `last_used`, and
  per-token tool gating. Tool-call audit and Agent activity include the token
  name. Personal facts carry `user`, `project:<id>` or `session:<id>` scopes,
  and recall can filter by scope. MCP `recall_memory` accepts a scope;
  `propose_forget_memory` queues a human-approved forget. Tokens carry fact
  scopes and cannot read/remember/forget facts outside them. Each token has a
  daily call budget, shown as calls today in Agent tokens.
- Open markdown tasks accept `@due(YYYY-MM-DD)`; the digest sorts them by due
  date and keeps overdue tasks visible. `engram ics`, `/api/calendar.ics` and
  Settings → Calendar export tasks and annual reminders as iCalendar. Calendar
  apps can subscribe through a revocable feed token created in Settings; the
  token is stored as a hash and grants access only to the calendar feed.
  Confirmed meeting notes are exported with start/end, location and `RRULE`;
  cancelled meetings are skipped. `notifications.meeting_reminder_minutes`
  adds a `VALARM` (default 10 minutes, 0 disables).
- GUI pass: Focus hides the shell for note/reader and `Esc` restores it; note
  actions follow the content; Search tools are contextual; icons use the new
  palette and the header uses a transparent mark. Search has an `h1`, dense
  `<a>` rows, `aria-current`, sanitized
  snippets and no visible rank scores; `/capture` renders once; digest empty
  state respects meetings/saved views/serendipity; Settings hides absolute
  paths; Ask errors are user-facing; inline `[n]` citations open and highlight
  their source; hovering a wikilink shows a note preview; highlight comments
  render as inline margin notes; note prose is
  16 px/1.7; the palette uses
  tonal surfaces and `--control-border`.
- Agent activity now includes totals, today's calls, errors, p50/p95 latency
  and the busiest tools/agents (`GET /api/agents/summary`).
- The browser tab title and header context now follow the current page
  (`atlas — engram`, `Search: atlas — engram`), and the header shows the
  engram mark.
- Encrypted backups: `engram backup --encrypt`, `POST /api/backup/encrypted`
  and **Settings → Encrypted backup** write a scrypt + AES-GCM archive.
  Restore detects the container and accepts a password; plain zip backups keep
  working. The `crypto` extra installs `cryptography`.
- Personal facts can be edited from the UI without retyping the key; **Export
  facts** / **Import facts** move the full fact set as JSON
  (`GET /api/memory/export`, `POST /api/memory/import`).
- The digest lists confirmed meetings for the next seven days with time and
  location, linking back to the meeting note; cancelled meetings are skipped.
  `engram notify` and the daily Telegram reminder also include meetings in the
  next three days with their start time and location.
- Weekly review: **Weekly review** on the digest, `engram weekly` and
  `POST /api/weekly` write `reviews/week-YYYY-Www.md` with the week's notes,
  open tasks, stale facts, due reviews and vault-health counts.
  `notes.weekly_review` writes it automatically on Monday after the digest time.
- Git sync UX: **Settings → Git sync** shows branch, remote, changed files and
  ahead/behind counts, then offers Commit, Pull, Push and Sync now. Pull uses
  `--ff-only`; a diverged branch stops instead of merging. `engram git`
  exposes the same actions.
- Static site export: `engram export --site out.zip` and **Settings → Export
  site** write an index plus one HTML page per note. Wikilinks are rewritten to
  exported pages, missing targets become plain text, duplicate note names get
  distinct pages, and the `attachments/` folder is copied with relative links.
- Read-only share links: **Share** in a note creates a revocable public URL
  (`/s/<token>`) rendered as standalone HTML with a restrictive CSP. Tokens are
  stored as hashes, rotating replaces the old link, and **Settings → Shared
  links** lists and revokes active links.
- Email capture pulls the newest IMAP messages into `inbox/email/` as markdown
  with from/to/subject/date and a `message_id`. `engram email`,
  `POST /api/email/pull` and Settings → Email expose it; Message-ID
  deduplication makes repeated pulls safe. Calendar invites create a
  `type: meeting` note under `inbox/meetings/` with start/end, organizer,
  attendees, location and action items parsed from the invite description.
  Allowed email attachments are saved under `attachments/` (deduplicated by
  content) and linked from the email note. Invite updates track `SEQUENCE` and
  `UID`; `STATUS:CANCELLED` marks the meeting cancelled and `RRULE` is stored.
  `email.poll_minutes` lets `engram serve` pull on an interval and records the
  last pull/error in `GET /api/email/status`.
- Repeating tasks use `@repeat(day|week|month)`. The digest has a **Done**
  action: a one-off task is checked off, a repeating task advances to its next
  due date and stays open (`POST /api/tasks/complete`). Repeating tasks export
  as iCalendar `RRULE`s.
  `engram notify` prints the overdue/today/coming-up list and can send it over
  Telegram for cron. Settings → Reminders turns on the same send inside
  `engram serve`, with a time and chat id; it runs once per day and skips days
  with nothing due.
- MCP over streamable HTTP: bearer auth, read-only by default, `propose_note`
  approval, per-call audit and a rate limit. `engram mcp` keeps stdio write
  access; mcp 2.x is supported. `ENGRAM_MCP_SCOPES=read` removes the proposal
  tool; Settings → Agent activity shows the latest tool calls.
- Proposal generation also suggests links between similar notes from vector
  similarity, not only shared entities. Link proposals are capped at 20 per
  day, and a rejected pair is remembered across both generators.
- Roam JSON exports import as nested markdown lists under `inbox/roam/`.
  `#tags` become frontmatter tags, `[[Page]]` links point at the imported
  paths, re-importing the same page is idempotent, and unresolved page and
  `((block))` refs are counted in the result.
- Apple Notes/HTML exports (a file or zip in the UI; a folder from the CLI)
  import as markdown under `inbox/apple/`; local images are copied to
  `attachments/` and the import is idempotent.
- Ask, save-answer and feedback now send the CSRF header. Streaming answers no
  longer fail with 403; a missing model returns the normal model error.
- The digest and graph views are thin compositions. `web/src/hooks/use-digest.ts`
  owns the digest and stats signals, effects and error, while
  `web/src/components/digest/sections.tsx` renders every digest section.
  `web/src/lib/graph-layout.ts` holds `SIZE`, `Placement` and `ring()`, and
  `web/src/components/graph/` holds the SVG canvas and neighbourhood panel.
  Signals, request order, markup, classes, ARIA, navigation and copy are
  unchanged.
- The PDF page is a feature package. `web/src/components/reader/pdf/page.tsx`
  now composes one page, `use-page-render.ts` owns the visibility and width
  observers plus the canvas/text-layer render effect, and `selection.ts` maps
  DOM selections to normalized `PdfSelection` rects and offsets. The page
  markup, classes, ARIA, refs, selection handlers, render dependencies,
  cancellation and error reporting are unchanged.
- The palette and answer surface are split into focused modules.
  `components/app/palette.tsx` keeps the palette composition and listbox,
  `palette-commands.ts` the items and fuzzy match, and `help.tsx` the shortcut
  help; `components/answer/panel.tsx` keeps the answer markup, `use-answer.ts`
  the signals, streaming and actions, and `sources.tsx` the citation chips.
  Props, exports, DOM, ARIA, state transitions, API calls and behavior are
  unchanged.
- The SQLite migrations module is a layer package.
  `engram.store.sqlite.migrations` became `migrations/`: `baseline.py` owns the
  schema baseline and `ensure_schema`, `registry.py` the checksums and
  `schema_migrations` rows, `apply.py` the locked application path and
  `version.py` `latest_version`. Public imports, checksums, locking, rollback
  behavior and error messages are unchanged.
- The GUI stylesheet is split by feature. `web/src/styles/app.css` became
  `web/src/styles/app/` partials imported in order from `web/src/main.tsx`; the
  selectors, declarations and cascade order are unchanged.
- The search and reader controllers are feature packages.
  `web/src/hooks/use-search.ts` and `web/src/hooks/use-reader.ts` stay the
  public entry points; `hooks/search/` holds `types.ts`, `use-search-query.ts`,
  `use-search-bulk.ts` and `use-search-table.ts`, and `hooks/reader/` holds
  `types.ts`, `use-reader-data.ts`, `use-reader-selection.ts` and
  `use-reader-actions.ts`. Signals, effect order, aborting, debounce,
  navigation, toasts, API calls and behavior are unchanged.
- The settings router and settings operations are split. `interfaces/web/routers/settings.py`
  became `interfaces/web/routers/settings/`: `crud.py` owns the read/write
  routes and `probe.py` owns `POST /api/settings/test`. In
  `application/operations/settings/`, `update.py` keeps persistence and
  `connection.py` owns `test_connection`. Route order, operation IDs, responses,
  the generated OpenAPI contract and the public imports are unchanged.
- `engram.store.sqlite` is connection-only. The package `__init__` exports just
  `connect` and `writing`; every table function now comes from its own module
  (`catalog`, `notes`, `memory`, `highlights`, `reviews`, `captures`,
  `proposals`, `insights`, `jobs`, `meta` or `migrations`). Import paths and
  behavior are unchanged.
- The insights store is split by domain. `store/sqlite/insights.py` became
  `store/sqlite/insights/`: `queries.py` owns logged queries, events and note
  views, `saved.py` saves and research state, `feedback.py` answer feedback,
  and `usage.py` model-call audit and usage totals. Callers import the concrete
  submodule; SQL, signatures and behavior are unchanged.
- The settings controller is a feature package. `web/src/hooks/use-settings.ts`
  became `web/src/hooks/settings/`: `types.ts` holds `SettingsMode`,
  `SettingsController` and the shared signal shapes, `data.ts` the signals,
  initial load and dirty/impact effects, `actions.ts` the save, maintenance and
  value actions, and `use-settings.ts` composes them as the public entry.
  Signals, effect order, toasts, API calls and behavior are unchanged.
- The note controller is a feature package. `web/src/hooks/use-note.ts` is now
  a thin composition over `web/src/hooks/note/`: `types.ts` holds `NoteMode`,
  `NoteController` and the shared signal shapes, `use-note-data.ts` the
  signals, stats load and note/links/related effects with the offline cache
  fallback, and `use-note-actions.ts` the save, conflict/queue resolution,
  remove, download and rename actions. The public entry still exports
  `NoteMode`, `NoteController`, `headings` and `readingMinutes`. Signals,
  effect order, toasts, navigation, API calls and behavior are unchanged.
- **Breaking:** the `annotation*` compatibility layer is gone. The Python
  aliases `annotate`, `list_annotations`, `remove_annotation` and
  `reanchor_annotations`, the store-level `*_annotation` aliases, the
  `GET/POST /api/annotations` and `POST /api/annotations/delete` routes, the
  `annotation_id` fields on review cards and review requests, and the
  `Annotation*` contract names were removed. Use `add_highlight`,
  `list_highlights`, `remove_highlight`, `reanchor_highlights`,
  `/api/highlights*` and `highlight_id` instead. The private
  `_first_json`/`_search`/`_SLUG` re-exports and the `asgi.serve` wrapper are
  gone too; import the runner from `engram.interfaces.web.serve`.
- The hybrid search path is split by stage. `application/retrieval/search/hybrid.py`
  now keeps only `search()` and `_search()`; `stages.py` owns `VectorCache`,
  `_as_matrix`, `cache`/`_cache`, candidate collection, RRF fusion and result
  shaping, and `literal.py` owns the exhaustive `matches()` scan. The pipeline
  order, cache stamp, filter gating, `floor_score`, fusion, dedupe distance,
  salience weight, rerank budget and result dicts are unchanged, and
  `search/__init__.py` re-exports the same names.
- The CLI parser is a package. `interfaces/cli/parser.py` became
  `interfaces/cli/parser/`: `__init__.py` builds the root parser and calls the
  five `add_parsers` functions, `indexing.py` registers ingest, find, ask,
  stats, reset and eval, `notes.py` the capture and note commands,
  `reading.py` the reading and research commands, `settings.py` config, backup
  and export, and `integrations.py` doctor, watch, telegram, contradictions,
  feedback, table, mcp and serve. Every subcommand, flag, default, `dest`,
  `choices`, `nargs`, help string and handler is unchanged; only the order in
  `--help` differs.
- The CLI note commands are a package. `interfaces/cli/commands/notes.py`
  became `interfaces/cli/commands/notes/`: `capture.py` holds add and triage,
  `memory.py` memory and entities, `links.py` links, `history.py` history,
  restore, rm and trash, `proposals.py` propose and proposals, and
  `properties.py` properties and notes. `notes/__init__.py` re-exports every
  `_cmd_*` handler, so the parser wiring, output, exit codes and command names
  are unchanged.
- The note UI is split into sections. `NoteEditor` now composes `editor/`
  modules for its banners, toolbar, edit pane and view pane, and `NoteSidebar`
  composes `sidebar/` modules for tags, properties, highlights and links. The
  exports, props, markup, CSS classes, labels, ARIA roles and handlers are
  unchanged.
- The static web layer is a package. `interfaces/web/static.py` became
  `interfaces/web/static/`: `files.py` holds the content types, the
  missing-client page and the file lookup, `downloads.py` the attachments,
  vault PDFs and vault export, and `routes.py` the registration in its
  previous order. `static/__init__.py` still exports `DIST_DIR`,
  `MISSING_UI`, `file_response` and `register`. Routes, headers, content
  types, status codes, body caps and the generated OpenAPI contract are
  unchanged.
- The web offline layer is a package. `web/src/lib/offline.ts` became
  `web/src/lib/offline/`: `storage.ts` holds the IndexedDB plumbing, `cache.ts`
  the note cache and `queue.ts` the queue, sync signals and flush loop, while
  `index.ts` re-exports every previous name and keeps the online/offline
  listeners. Imports, types and behavior are unchanged.
- The settings registry is split by responsibility. `config/registry/registry.py`
  now holds only the catalog (`SETTINGS`, `GROUPS`, the lookups and the file
  name/version); parsing and resolution live in `values.py`, rendering and
  mutation in `write.py`, and the Settings page data in `describe.py`.
  `config.registry` re-exports the same public names, and setting labels,
  values, precedence, secret handling, error messages and the file format are
  unchanged.
- The HTTP routers are grouped by domain. `interfaces/web/routers/notes.py`
  became `notes/` with `read.py` (notes, links, list, properties), `schema.py`,
  `write.py` (create, rename, delete), `bulk.py` (tags, bulk, undo, property)
  and `capture.py`; `reading.py` became `reading/` with `items.py`,
  `highlights.py` (including the deprecated annotation aliases and PDF pages)
  and `reviews.py`. Each `__init__.py` includes its sub-routers in the original
  registration order, so every path, method, handler name, decorator and the
  generated `openapi.json` / `generated.ts` are unchanged.
- The web components are grouped by feature. `web/src/components/` now has
  `app/`, `answer/`, `note/`, `search/`, `reader/` (with `reader/pdf/`),
  `settings/`, `capture/` and `common/`, and each file is named by its
  responsibility (`header.tsx`, `panel.tsx`, `editor.tsx`, `controls.tsx`,
  `body.tsx`, `section-parts.tsx`, `modal.tsx`, `highlight.tsx`, ...).
  `PdfReader`, every other export, the markup, CSS classes, labels, ARIA roles
  and behavior are unchanged; only import paths and file names moved.

- The web API contract is grouped by domain. `interfaces/web/schemas.py` and
  `interfaces/web/requests.py` became `interfaces/web/contracts/`: `common.py`
  holds the base models, probes and shared primitives, while `search.py`,
  `notes.py`, `reading.py`, `settings.py` and `operations.py` own their
  response models and request bodies together. Routers, streaming, uploads,
  security probes and the reading test import the domain module they use, and
  `contracts/__init__.py` re-exports every old name. Model names, fields,
  aliases, defaults, `extra="allow"` and the generated `openapi.json` /
  `generated.ts` are unchanged.
- The top-level `engram` layout keeps one module only where it has an owner.
  `core/prompting/prompt.py` became `core/prompt.py`, `parse/sources/url.py`
  became `parse/url.py` and `interfaces/mcp/server.py` became
  `interfaces/mcp.py`; the single-module folders are gone. `config.py`,
  `aliases.py` and `settings_registry/` became the `config/` package
  (`config/loader.py`, `config/aliases.py`, `config/registry/`), so
  `from engram.config import Settings, load` and
  `from engram.config import registry` are the public paths.
  `evaluation.py` moved to `application/retrieval/evaluation.py`, next to the
  search it measures. `api.py` dropped the stdlib re-exports and the
  `llm`, `url_reader`, `_now` and `_slug` shims; the deprecated Python
  `annotation*` aliases and the `/api/annotations*` routes stay. Imports,
  settings names, registry order, schemas and behavior are unchanged, and
  `tests/unit/test_layout.py` fails the build when a leaf folder holds exactly
  one module or a folder is left empty, and the same test keeps every
  `web/src/components` feature folder at two or more modules.
- `engram.application` is grouped into domains. `indexing/`, `notes/` and
  `properties/` live under `content/`; `search/`, `answers.py` and
  `related.py` under `retrieval/`; `reading/`, `imports/` and the split
  capture modules under `library/`; `entities.py`, `links.py`, `graph.py`,
  `timeline.py` and `digest/` under `knowledge/`; `proposals.py` and
  `contradictions.py` under `curation/`; saved searches and research runs
  under `research/`; and `backup/`, `settings/`, `status.py`, `jobs.py`,
  `feedback.py` and `activity.py` under `operations/`. `captures.py` split
  into `capture.py`, `uploads.py`, `audio.py` and `web.py`, and `research.py`
  into `saved.py` and `run.py`. `clock.py` stays at the top. Every function
  keeps its name and behavior, each package `__init__.py` keeps its
  re-exports, `api.py` re-exports the same public names, and new
  import-linter contracts enforce the domain direction. `application/README.md`
  records the tree and the two deliberate sideways edges (digest to due
  reviews, research to proposals).

- The web API client is a facade over `web/src/api/endpoints/`. `client.ts`
  still exports the same `api` object and `csrfToken`; `http.ts` owns fetch,
  CSRF and error handling, and `search.ts`, `notes.ts`, `reading.ts`,
  `settings.ts` and `jobs.ts` group the methods by domain. Request paths,
  payloads, response types and cache keys are unchanged, and `generated.ts`
  is untouched.
- Note state is split by concern. `use-note.ts` keeps load/save/conflict,
  rename and delete orchestration; `use-note-queue.ts` owns the cached copy
  and offline queue; `use-note-highlights.ts` owns annotations; and
  `use-note-properties.ts` owns schema, drafts and property saves. Pure
  `headings`, `readingMinutes` and `bodyOf` moved to `lib/note-text.ts` and are
  re-exported from `use-note.ts`. The controller shape, request paths,
  `If-Match`/conflict handling and offline cache keys are unchanged.

## 0.1.3 - 2026-12-03

- `pdf-reader.tsx` is a thin composition over `use-pdf-document`, `pdf-page` and
  `pdf-overlay`. The hook owns the lazy PDF.js runtime, worker URL, document
  loading, progress/status and failures; the page owns DPR-scaled canvas
  drawing, lazy pages, the text layer and selection; the overlay owns normalized
  highlight rects. The public `PdfReader`, `PdfRect` and `PdfSelection` exports,
  markup, CSS classes, `[pdf]` diagnostics, fallback behavior and e2e selectors
  are unchanged.
- `settings_registry.py` is now the `settings_registry/` package. `types.py`
  owns `Setting`/`SettingError`; `registry.py` aggregates the group tuples and
  keeps every lookup and file/environment helper (`SETTINGS`, `BY_KEY`,
  `SECRET_KEYS`, `RESTART_FIELDS`, `resolve`, `dump`, `parse_document`,
  `write`, `remove`, `backup`, `settings_file`, `describe`); `groups/` holds
  one module per Settings UI group, including `meaning.py` for "How meaning is
  compared". The package `__init__` re-exports the old public names, and the
  group order is unchanged, so no setting key, default, label, help text,
  choice, env name or UI order changes. `settings_registry/README.md` records
  the map and `docs/architecture.md` the rule.
- The remaining large web views are thin route components over hooks and
  presentational pieces. `use-settings`, `use-capture`, `use-drop-zone`,
  `use-reader`, `use-search` and `use-app-shell` own the state and effects;
  settings sections/save bar/maintenance, capture modal/drop zone, reader
  toolbar/body/highlights, search controls/results/sidebar and the shell nav
  render them. Markup, CSS classes, ARIA roles, labels and e2e selectors are
  unchanged. `api/client.ts`, `api/generated.ts` and `lib/offline.ts` were
  deliberately left whole.
- `engram.api` is now a thin facade. The last use cases moved out of `api.py`
  into focused `application/` modules: `answers`, `status`, `entities`,
  `captures`, `links`, `proposals`, `contradictions`, `related`, `research`,
  `jobs`, `feedback`, `timeline`, `graph` and `activity`; folder/Evernote
  import joined `application/imports/`, and highlight create/list/delete
  joined `application/reading/highlights.py`. `api.py` re-exports every name
  it previously exposed, including `llm`, `url_reader`, `_now` and the
  deprecated annotation aliases, so imports, HTTP schemas and behavior are
  unchanged. `application/README.md` and `docs/architecture.md` record the new
  layout.
- `engram.interfaces` is laid out by surface. `cli.py` became `cli/` with
  `app.py` (entry point), `parser.py` (argparse) and `commands/` grouped into
  index, notes, reading, settings and integrations. `telegram.py`,
  `watcher.py` and `doctor.py` became packages separating transport/loop from
  glue, and `web/security.py` became `web/security/` with `config`, `net`,
  `headers`, `limits`, `guard` and `probes`. Every package `__init__` re-exports
  the old public names, so `engram.interfaces.cli:main`, `from
  engram.interfaces import watcher`/`telegram`/`doctor` and `from .security
  import cfg_of, fail, secure` are unchanged. No behavior, HTTP schema or
  import path changes.
- `store` keeps its name, but `sqlite.py` is now the `store/sqlite/` package:
  connection/migrations, meta, catalog (files/chunks/vectors/FTS), memory,
  notes, highlights, reviews, captures, proposals, insights and jobs each live
  in a domain module. `sqlite/__init__.py` re-exports the old public names, so
  `from engram.store import sqlite` is unchanged. `schema.sql` and
  `migrations/` stay at the store root.
- `providers` is split by capability: `embeddings/` (service + backends),
  `llm/` (chat, transcribe) and `rerank/` (service + backends). The shared
  model-call audit moved to `providers/usage.py`, and the package re-exports
  the old `embeddings`, `llm` and `rerank` names through its `__init__`.
- `parse` is split by input kind: `documents/` (markdown, HTML, PDF, front
  matter, Evernote ENEX) and `sources/` (URL fetch). `enex.py` became
  `documents/evernote.py`; the write-side folder importer moved to
  `application/imports/folder.py`, so `parse` no longer writes to the vault.
- `engram.application` is laid out by domain. The flat `index.py`, `notes.py`,
  `properties.py`, `search.py`, `digest.py`, `backup.py`, `export.py`,
  `settings.py` and `health.py` modules became `indexing/`, `notes/`,
  `properties/`, `search/`, `digest/`, `backup/` and `settings/` packages whose
  files are named by responsibility (`ingest.py`, `write.py`, `lifecycle.py`,
  `hybrid.py`, `archive.py`, `update.py`, `health.py`, ...). Every subpackage
  re-exports its old names and `engram.api` keeps the same facade, so no
  behavior, HTTP schema or import path changes. `application/README.md` and
  `docs/architecture.md` document the dependency direction.
- `engram.application` is now the real use-case layer: indexing, notes,
  properties, search, digest, backup/export, settings/health and reading live
  in focused modules under `application/`, and `application/reading.py` became
  a package. `api.py` re-exports every moved name, so imports through the
  facade are unchanged. `import-linter` now enforces that `application` does
  not import `api`, and the old lazy `api` imports are gone. Pure helpers
  moved to `core/text/slug.py` and `core/text/properties.py`.
- `core` is split by domain: `text/` (chunk, entities, links, tasks),
  `retrieval/` (query, ranking, simhash, metrics) and `prompting/` (prompt).
  `search.py` became `retrieval/ranking.py`, `answer.py` became
  `prompting/prompt.py`, and FTS quoting moved next to query parsing.
  `core/__init__.py` keeps the old module-level imports working, and
  `import-linter` contracts keep the three domains independent.

## 0.1.2 - 2026-12-03

- Runtime hardening: JSON and file handlers run in Starlette's threadpool
  instead of blocking the event loop; multipart/model work uses
  `run_in_threadpool`; `BodyLimitMiddleware` counts real request bytes so a
  chunked body cannot bypass the cap, and non-identity content encodings are
  rejected; `create_app()` refuses `WEB_CONCURRENCY > 1` because CSRF, rate
  limits, stream slots and background loops are process-local.
- Quality gates: `lint-imports` enforces that `core` and `store` stay
  independent and that nothing below `interfaces` imports it; Biome lints the
  web client; CI publishes CycloneDX SBOMs for Python and npm; a manual
  `eval-real` workflow measures a real embedding endpoint without touching the
  deterministic CI baseline.
- One vocabulary for saved passages: migration `0018` renames the
  `annotations` table to `highlights`, and `reviews`/`chunks` use
  `highlight_id`. Canonical HTTP is `GET/POST /api/highlights` and
  `POST /api/highlights/delete`; `GET/POST /api/annotations` and
  `/api/annotations/delete` remain deprecated aliases for the released UI.
  Reviews prefer `highlight_id` and keep `annotation_id` as a response alias.

## 0.1.1 - 2026-12-03

- Web transport moved from the stdlib handler to FastAPI + Uvicorn. `asgi.py`
  is now an app factory split into `security`, `static`, `streaming`,
  `uploads`, `routers/` and `serve.py`; the old `routes.py` and `server.py`
  shim are gone, so there is one HTTP layer instead of two.
- Pydantic request models for every JSON body, and JSON handlers return
  models so `response_model` validates at runtime. Nested digest, job,
  property, settings, highlight and usage shapes are now part of OpenAPI.
- Client types come from `web/src/api/generated.ts`; the hand-written
  duplicates are removed.
- `note.tsx` and `settings.tsx` split into hooks and components. Playwright
  fails on serious or critical axe violations for Digest, Reader, Review and
  Settings.
- Visual PDF reader: PDF.js canvas pages, selectable text layer, lazy pages,
  normalized highlight overlays, `/api/file`, and a text fallback when the
  worker cannot start.
- Durable SQLite state: `busy_timeout`, a process-wide writer queue, checksum
  migrations, persisted reindex jobs and single-use bulk undo.

## 0.1.0 - 2026-12-03

- `engram doctor` checks Python, vault writability, index state, model
  consistency and endpoint reachability.
- `-v/--verbose` turns on structured logging; library code no longer prints.
- Error taxonomy in `core/errors.py` (`ConfigError`, `IndexStale`,
  `ModelUnavailable`, `Conflict`, `VaultMissing`), all still `RuntimeError`.
- `--version` reports the short commit when running from a checkout.
- Static serving supports nested assets with correct MIME types
  (`.webmanifest`, `.png`, `.woff2`, `.json`, `.mjs`).
- Web client scaffolded in `web/` (Vite + TypeScript + Preact + signals,
  Vitest); `npm run build` emits `src/engram/interfaces/web/dist`, which ships
  inside the wheel. `ENGRAM_WEB=dist` previews it; the classic page stays the
  default until S8.18.
- Schema migrations: forward-only SQL in `store/migrations/`, versioned in
  `meta.schema_version`; `reset` keeps durable tables (ADR-0001 amendment).
- Kill switches: `ENGRAM_RERANK`, `ENGRAM_MEMORY`, `ENGRAM_GRAPH`,
  `ENGRAM_PWA`.
- Evaluation harness: a 30-note synthetic corpus, 50 questions, recall@5 /
  MRR / nDCG@5, `engram eval` with a baseline that refuses comparison across
  changed conditions, and a CI gate at a two-point drop.
- Answer contract tests: refusal without context, citations in the prompt,
  numbered sources returned.
- Front matter: `tags` and `created` are parsed and indexed (migration 0002),
  ready for tag and date filters.
- Chunking never splits inside a fenced code block and packs small blocks.
- Search refuses to run when the index was built with another model, and a
  query with no keyword match and a near-zero vector score returns nothing.
- Retrieved text is wrapped in `<untrusted nonce=...>` and the prompt states
  it is data, not instructions (ADR-0009). `find --explain` shows both ranks.
- Query filters `path:`, `tag:`, `after:` and `before:` are applied before
  retrieval, not after fusion.
- Pluggable reranker (`off`, `fake`, `cross-encoder`, `llm`), off by default
  so a search never costs a model call unless configured.
- `engram find --all` counts every literal occurrence per file.
- Near-duplicate passages collapse at query time via a 64-bit simhash
  (migration 0003); the duplicate stays in the index.
- `scripts/bench.py` measures build, embedding and search latency separately.
  Caching the vector matrix as one numpy array took search p95 from 215 ms to
  63 ms at 10k chunks.
- `engram add` captures text, a file or a URL into `inbox/` with front matter,
  deduplicates by content hash and indexes immediately (`--no-index` to skip).
- URL capture refuses non-http schemes and private, loopback, link-local or
  metadata addresses, on every redirect hop.
- `engram triage` lists inbox notes that have no tags yet.
- `engram watch` re-indexes on change; the signature lives in `meta`, so a
  restart does not trigger a pointless full ingest. Ingest is serialised with
  a lock and the watcher also runs inside `engram serve`.
- `engram import` copies a markdown tree or an Evernote `.enex` export into
  the vault. Captures commit before an optional index run, so a deferred
  index no longer loses the dedupe record.
- `engram telegram` captures messages over long polling: plain text is saved
  as a note, a bare URL is fetched and saved with its title. The transport is
  a protocol, so the handler is tested without a network.
- Memory: ingestion records `note.added` / `note.updated` / `note.removed`
  events, extracts entities (tags, multi-word names, aliases) and stores
  mentions with dates. `engram memory "<entity>"` prints the timeline;
  `engram entities --rebuild` re-extracts; `--eval` scores precision against a
  labelled fixture (20 cases, target 0.8). LLM extraction is opt-in and falls
  back to the rules. Salience is recency × mentions × pin, stored, and can
  nudge ranking with `ENGRAM_SALIENCE=on`.
- Notes: `[[wikilinks]]` are parsed on ingest into a `links` table with
  backlinks, outgoing links and a broken-link report; renaming a note rewrites
  inbound links. Every ingest snapshots a revision (pruned to
  `ENGRAM_REVISIONS`), restorable with `engram restore --revision`. `engram rm`
  moves to `.engram-trash`, which is excluded from the index. MCP and the CLI
  share `api.write_note`, which writes atomically and honours a sha
  precondition. Fixed: revisions were ordered by a second-resolution
  timestamp (now by insertion), and `![[embeds]]` were parsed as links.
- Proposals (ADR-0010): `engram propose` suggests merges for near-duplicate
  notes and links for notes that share an entity but do not link each other.
  Accepting a link appends a wikilink through the write path; accepting a merge
  moves the duplicate to the trash. Rejections are remembered by signature and
  never re-proposed.
- Contradictions: `engram contradictions` asks the model about pairs of
  mentions of the same entity; `--eval eval/contradictions.yaml` scores
  precision and recall on ten labelled pairs.
- Resurfacing: every search and answer is logged with its result count;
  `engram digest` assembles recent changes, open tasks, "on this day",
  projects in motion, zero-result queries, one note worth revisiting and
  saved searches. `engram related` ranks neighbours by content plus shared
  entities and prints the reason. `engram saved` manages saved searches.
- Fixed: a UTF-8 BOM (common from Windows editors) made front matter
  invisible, which silently dropped `project`, `created` and `tags`.
- Web API: `/api/digest`, `/api/related`, and a reindex job
  (`POST /api/jobs/reindex`, `GET /api/jobs/{id}`) that runs in a background
  thread and reports counters. `docs/prototype/index.html` is the interface
  prototype: desktop and mobile, with the token palette.
- Web client: Preact shell with a history router, a signals store, design
  tokens, dark mode, four views (digest, search, note, settings), loading,
  empty and error states, toasts, and a reindex button that polls the job.
  The server serves `dist` with an SPA fallback when `ENGRAM_WEB=dist`.
- Command palette (Ctrl/Cmd+K) with fuzzy actions and live vault search,
  keyboard map (`/`, `j`/`k`, Enter, `?`, Esc), focus trap and focus
  restoration. Lighthouse on the digest page: 1.00 accessibility, 1.00 best
  practices, 1.00 SEO. `npm run size` enforces 150 kB JS / 20 kB CSS gzip
  (currently 13.4 / 2.4). A Python test compares every response with the
  TypeScript types, so a server rename breaks CI.
- Streaming answers: `POST /api/ask/stream` sends NDJSON over chunked HTTP/1.1
  with a four-stream cap and a 30 s write timeout. The client renders tokens
  as they arrive, keeps distinct states for no results / no answer / model
  down, copies the answer with its sources, and announces completion with
  `aria-live`.
- Chunks store character offsets (migration 0010), so a citation chip opens
  the note with the exact passage highlighted in the source panel.
- Search updates as you type (120 ms debounce, `replaceState`, request
  abortion), so the URL follows without filling the history.
- Answers can be saved with `POST /api/notes` (through the same write path),
  rated with `POST /api/feedback` (stored in a `feedback` table), and exported
  as candidate eval questions with `engram feedback --export`. Follow-up
  questions carry the last two turns as context. Filter chips show
  `path:`/`tag:`/`after:` tokens and remove them on click. The palette offers
  recent searches.
- Answers can be checked: `POST /api/verify` lists sentences the sources do
  not support. `POST /api/extract` (and `engram table`) turns results into a
  table of quoted fields with CSV export.
- The web client is now the default UI; `static/` is gone and a missing build
  shows a one-screen instruction instead of a blank page.
- Notes render as sanitised markdown (marked + DOMPurify, with XSS fixtures in
  Vitest) with a table of contents, reading time and modified time. An editor
  writes through `POST /api/notes` with an `If-Match` sha: a changed file
  returns 409 and the panel offers "load theirs" or "keep mine". Rename and
  delete (to trash) are in the toolbar, and backlinks/outgoing links come from
  `GET /api/links`.
- Tags: `GET /api/tags` lists counts, `POST /api/notes/tags` rewrites front
  matter tags through the write path, the note view adds and removes chips,
  and a Tags page links each tag into search. A Timeline page groups notes by
  month, filterable by tag. When the vault has `.obsidian/`, the note offers an
  `obsidian://` deep link.
- Annotations: select a passage in the note view to record a highlight and an
  optional comment; annotations are keyed by path, survive reindexing, and
  appear in the note's panel (`GET/POST /api/annotations`).
- Link explorer: `GET /api/neighbourhood?path=` returns the note's links up to
  two hops, drawn as a static ring with a text list; the full graph is capped
  at 1 500 notes, lazy-loaded as its own chunk, and disabled entirely with
  `ENGRAM_GRAPH=off`.
- Bulk actions: select many notes in search results to add a tag, move them to
  a folder, or trash them. The server keeps an exact snapshot and `Undo`
  restores the previous state (`POST /api/notes/bulk`, `/api/notes/undo`).
- Typed properties: define a schema in Settings (text, number, date, select,
  multi-select, checkbox, url, person), per folder or vault-wide. Values live
  in front matter, are indexed for filters, and drive a Notes page with
  `status=active`-style filters and sorting. Changing a type migrates existing
  values and reports the count; `engram properties` and `engram notes --where`
  do the same from the terminal.
- Browser capture: `Ctrl+Shift+N` (or `Alt+N`) opens quick capture for text,
  tags, URLs and voice. Dropping files anywhere uploads them with per-file
  progress; markdown/text become notes, images and documents go to
  `attachments/` (25 MB, deduplicated by hash) and resolve through
  `GET /api/attachment`. `POST /api/upload` is multipart with an allowlist,
  filename sanitising and a traversal guard; `POST /api/transcribe` forwards a
  recording to an OpenAI-compatible `/audio/transcriptions`
  (`ENGRAM_STT_MODEL`, default `whisper-1`). A vault with only the starter note
  gets onboarding instead of a blank digest.
- `engram ingest` reconciles the index with the vault: deleted, emptied and
  renamed notes no longer stay searchable (S2.1).
- Settings: `ENGRAM_HOME/settings.toml` (atomic write, `0600` when it holds a
  secret, versioned). One registry in `settings_registry.py` defines type,
  range, group, simple/advanced level, restart requirement, label and help for
  every setting; defaults < file < environment, with environment-fixed values
  shown as locked. `engram config list|get|set|unset|export|import` prints the
  human label and the technical name. Errors are sentences ("Results per page
  must be at most 50"), never tracebacks.
- Settings page: simple mode with ten everyday choices, advanced mode with
  eight searchable groups, per-control default, reset, help and technical name,
  impact preview, dirty-state Save/Discard bar, restart banner, masked
  write-only secrets with a 10-second reveal, Test connection, reindex with
  live counters, health panel, export/import and reset-all with an automatic
  backup. The daily digest has a time; safe settings reload on the next
  request, and the rest say "restart". Every change lands in the event log.
- Migration race fixed: first connections from several request threads now
  take a process-wide lock, so a fresh database cannot be half-migrated.
- Offline and mobile: `vite-plugin-pwa` emits a versioned service worker and a
  manifest with 192/512/maskable icons, standalone display and a share target
  (`POST /share`, multipart). The shell precaches; a new build offers Reload.
  The last opened notes live in IndexedDB for offline reading only. Captures,
  URLs and note edits made offline wait in a queue and flush on reconnect;
  notes show pending/conflict/failed with keep-mine, keep-theirs or keep-both.
  Small screens get a bottom bar, capture button, safe-area insets and 44 px
  touch targets. The install prompt appears in the header and the menu sheet.
  Recorded usability pass in `docs/usability.md`.
- Request boundary: `Host` and `Origin` allowlists, CSRF token
  (`GET /api/csrf`, `X-CSRF-Token`), a 2 MB JSON cap, CSP, no-referrer,
  nosniff and frame denial. Per-address model-call rate limit with
  `Retry-After`, optional trusted-proxy address, and a per-question model-call
  budget. `/healthz` and `/readyz` for probes.
- Backup and release: `engram backup` (vault + SHA-256 manifest, optional
  index copy) and `restore` (verifies before writing, then rebuilds);
  `engram export` for the vault zip, a note (md/html) and the digest, also in
  the GUI. Attachments are served only from `attachments/`, with a type
  allowlist, `Content-Disposition`, a sandbox CSP and private cache headers.
- Ops docs and flow: multi-stage non-root Docker image with pinned base
  digests and a healthcheck; tag release workflow for wheel and GHCR image;
  `scripts/demo.sh` and `demo.ps1` pin `ENGRAM_EMBED=hash`; user guide,
  troubleshooting, privacy and TLS notes.
- Model audit: migration 0014 adds `model_calls` (model, purpose, prompt hash,
  token counts, latency) with no prompt or note text, and Settings shows usage
  per day and purpose.
- Reading and review: save a URL into `reading/` with url/title/author/saved/
  status; the extracted text is stored in the note. A reader view with a
  65-character measure, progress, `j`/`k`, a clean text layer for PDFs, and
  highlights saved with offsets, quote, comment, page and normalised rects.
  Re-anchoring moves a highlight after edits and marks it orphaned rather than
  deleting it. One click turns a highlight into a linked note. Search indexes
  every highlight with its source and comment. Highlights group by source,
  date or tag; export as a quote. Reviews use 1/3/7/21/60-day intervals,
  remembered/forgot/later, a capped daily queue and one digest section.
  `engram readwise` imports CSV/JSON with dedupe. Migration 0015 adds the
  review and digest-memory tables.
- Prompt-injection fixtures: eight adversarial notes under `eval/injection/`
  with tests that every retrieved passage stays inside `<untrusted>` and the
  data rule is stated by the system prompt.
- Audio import: `engram audio file.m4a` transcribes through the configured STT
  endpoint and writes the transcript to the inbox, with tags and a title.
- Scheduled research: saved searches can be `daily`, `weekly` or `off`; the
  server and `engram research` run due ones, write one review note of new
  results, remember what was already shown, and put the batch in the proposal
  queue. Migration 0016 adds the frequency and seen tables.
- Durable SQLite state: every connection sets `busy_timeout=5000`,
  `synchronous=NORMAL` and keeps WAL; a process-wide writer queue serialises
  write transactions while reads stay concurrent. Migration 0017 adds `jobs`,
  `undo_batches` and `undo_items`, so a reindex job or a bulk undo survives a
  restart; the newest 10 undo batches and 20 jobs are kept.
- Migration registry: `schema_migrations(version, checksum, applied_at)`
  records each file atomically in its own transaction and refuses a changed
  checksum or a duplicate version, while keeping `meta.schema_version` in
  sync for existing databases.
