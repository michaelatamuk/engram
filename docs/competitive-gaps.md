# Competitive gaps and roadmap

This is a product audit and an execution plan, not a wish list. It records what
engram already does well, what other second-brain systems do that engram does
not, and the order in which those gaps are worth closing.

- **Version on main:** `0.2.0` (last tagged release: `0.1.3`).
- **Positioning:** the vault stays markdown; the index is disposable; answers
  cite the vault; the agent layer is optional.
- **Segment:** single-user, local-first. Enterprise, team and code-search
  products are references, not priorities.
- **Evidence:** competitor notes come from public documentation and product
  pages, not hands-on trials. Verify before committing to a slice.

## How to use this document

- `- [x]` means shipped and verified; `- [ ]` means open.
- Priorities follow user jobs, not competitor categories:
  - **P0:** capture in <10 s, import an existing vault, find it, ask with
    citations, keep the vault healthy.
  - **P1:** write daily, link/transclude, view typed properties, review/enrich,
    use an agent safely, sync two devices.
  - **P2:** tasks/reminders, publish, automations, connectors, extensions.
  - **P3 / non-goal:** canvas, real-time multi-user, localization, hosted email,
    custom CRDT, plugin marketplace.
- A slice is the smallest unit that ends with a demo, tests and docs. One slice
  = one branch/PR.
- Every slice must name its UI path or be explicitly operator-only; see
  [UI exposure](#ui-exposure).
- Definition of done: goal, why now, depends, size, demo, acceptance
  (Given/When/Then with numbers), tests (unit/integration/e2e/eval), privacy and
  egress, performance, kill switch, ADR/docs, owner. Reuse the roadmap's DoD.
- Structure gate for every slice: top-level allowlist, no single-module or junk
  folders, module budgets, `tests/unit/test_layout.py`, `lint-imports`, `ruff`
  and `mypy` stay green; update `docs/architecture.md` when a boundary moves.
- Check a box only when its acceptance is demonstrable and CI covers it; link
  the PR or ADR next to the box.

## Already strong

- [x] Markdown vault is the source of truth; SQLite can be deleted and rebuilt.
- [x] Hybrid retrieval: vectors + BM25 + RRF + optional rerank.
- [x] Answers with numbered citations and a citation-check pass.
- [x] Reader for articles and PDFs, highlights, highlight-to-note, spaced review.
- [x] Saved searches, scheduled research and a daily digest.
- [x] Typed properties, backlinks, graph, entities and mention memory.
- [x] CLI, Telegram, MCP server, HTTP API and a PWA.
- [x] Offline note cache/queue, Chromium PWA share target, single-user security.
- [x] Deterministic evaluation gate for retrieval quality.
- [x] Export vault and export/import settings from the GUI.

## Competitive gap matrix

| Layer | Engram today | Common elsewhere | Segment | Decision |
|---|---|---|---|---|
| Capture | URL/CLI/Telegram/Android share | browser clipper, iOS shortcuts, OCR, email/meeting | personal | copy clipper, shortcuts, OCR; no native apps |
| Knowledge model | properties, backlinks, page links | block refs, daily notes, databases/views, canvas | personal | copy refs/daily/table; defer canvas |
| AI | single-shot cited answers | agentic research, connectors, enrichment | personal | copy cited research; no enterprise graph |
| Sync | self-hosted single user | git sync, managed sync, E2E, CRDT | personal | git UX + encrypted backup; no custom CRDT |
| Collaboration | single user; read-only note links | sharing, comments, multi-user spaces | team | no multi-user; extend read-only publishing |
| Workflow | digest and saved searches | tasks/reminders, calendar, automations | personal | later, safe rules only |
| Platform | CLI/API/MCP | extension API, plugin SDK, localization | both | extension API later; no marketplace |

References worth studying: Obsidian Bases and JSON Canvas, Readwise Reader and
Matter, Quartz/Obsidian Publish, Notion AI Agents, NotebookLM, Khoj, Mem,
Reflect, Glean/Dust/Onyx (enterprise, do not copy the segment), LangGraph,
CrewAI, OpenAI Agents SDK, Mem0/Zep/Letta for memory.

## UI exposure

The web UI is the default client. A feature is not done when it is only
reachable from the CLI or HTTP API, unless it is explicitly operator-only
(`ingest`, `watch`, `telegram`, `mcp`, `serve`, `doctor`).

### Current matrix

| Feature | Web UI | HTTP API | CLI | Verdict |
|---|---|---|---|---|
| Capture text/link/file/voice | yes | yes | yes | done |
| Hybrid search + cited answer | yes | yes | yes | done |
| Bulk tag/move/delete + undo | yes | yes | - | done |
| Table extraction + CSV | yes | yes | yes | done |
| Note edit/rename/delete/export | yes | yes | yes | done |
| Reading/PDF/highlights/reviews | yes | yes | partial | done |
| Digest | yes | yes | yes | done |
| Graph/tags/timeline/notes views | yes | yes | partial | done |
| Settings/health/usage/reindex | yes | yes | yes | done |
| Export vault | yes | yes | yes | done |
| Saved searches/research | read-only in digest | no | yes | **U1** |
| Proposals/contradictions | no | no | yes | **U2** |
| History/trash/restore | no | no | yes | **U3** |
| Property schema editor | values only | yes | yes | **U4** |
| Import Evernote/folder/Readwise | no | no | yes | **U5** |
| Vault restore | no | no | yes | **U5** |
| Entities/memory | no | no | yes | **U6** |
| Feedback export / eval | no | no | yes | operator/dev only |
| Watch/Telegram/MCP/serve/doctor | no | partial | yes | operator only |

### UI parity slices (0.2.x)

- [x] **U1 - Saved searches UI.** Create, update, remove, set frequency, run
  research and see only new results. Exit: the digest's saved list is editable
  and `research` can be triggered from the UI.
- [x] **U2 - Proposal review UI.** List merge/link proposals, accept, reject and
  show contradictions. Exit: every proposal action is available without CLI,
  with the same undo/trash safety.
- [x] **U3 - History and trash UI.** Revision list, preview, restore a
  revision, list trash and restore from trash. Vault-zip restore stays in U5.
  Exit: a note deleted or edited by mistake is recoverable from the web UI.
- [x] **U4 - Property schema UI.** Add, edit and remove property definitions,
  including type, options and scope. Exit: schema changes do not require
  editing `.engram/properties.json`.
- [x] **U5 - Import and restore UI.** Evernote/Readwise import plus vault
  restore, with progress and a dry-run summary. Exit: onboarding needs no CLI.
- [x] **U6 - Memory/entities UI.** Entity list, salience, mentions and “what do
  I know about X” in a note or digest panel. Exit: memory is inspectable and
  correctable from the UI.

## Plan slices

### 0.3 - Capture and first run

- [x] **C0 - Core-loop polish.** Group passages by note, explain “why this
  matched”, improve zero-result guidance. Depends: none. `S`. Exit: three
  passages from one note collapse to one result with a count; the GUI shows
  vector/BM25/rerank; zero-result state suggests filters; e2e and perf pass.
- [x] **C1 - Browser capture.** Bookmarklet first, extension second. Depends:
  capture API, auth/CSRF, canonical URL policy. `M`. Exit: clipping a selection
  writes URL/title/quote; the same canonical URL updates one note (revision +1,
  no duplicate); unauthenticated POST -> 401; bad Origin -> 403.
- [x] **C2a - Markdown folder import.** Notion, Logseq and Obsidian exports
  that are already a markdown tree. Depends: import model. `S`. Exit: a folder
  of `.md` files imports under a target folder, preserves relative paths and is
  idempotent; the target cannot escape the vault.
- [ ] **C2b - Roam JSON and Apple Notes.** Add the remaining export formats.
  Depends: import model, attachment handling, link rewrite. `M`. Exit:
  fixtures with 100 notes/300 links/30 attachments import at >=98% notes,
  >=95% links, 100% tags, 0 duplicate paths; unresolved links reported. Roam
  pages import as nested lists with rewritten page links and tags; Apple
  Notes/HTML folders, zips and local images import too. The 100-note fidelity
  fixture and attachment edge cases are open.
- [ ] **C3 - OCR for printed text.** Screenshots and photos into searchable
  text. Depends: attachment indexing, OCR provider decision. `M`. Exit: 20
  printed fixtures at >=95% character accuracy, indexed <10 s, local OCR by
  default, no egress unless configured; failed OCR leaves attachment + warning.
  Handwriting stays a non-goal.
- [ ] **C4 - Phone capture delta.** Android share target already ships; add iOS
  Shortcuts/widgets and a paste fallback. Depends: auth, offline queue. `M`.
  Exit: iOS Shortcut creates a note in <10 s; offline capture flushes; no
  duplicate; conflict is visible.
- [ ] **C5 - Email and meeting capture.** IMAP pull and meeting notes with
  participants/date/action items. Depends: connector/task model. `L`. Exit: 10
  email fixtures with Message-ID dedupe; meeting note has participants/date/
  actions; no hosted MX; no egress by default. IMAP pull, Message-ID dedupe,
  CLI, API and Settings are on `main`; ICS invites become meeting notes with
  participants, time, location and action items; allowed attachments are saved
  and linked, `engram serve` can poll IMAP on an interval, and invite
  updates/cancellations follow `SEQUENCE`/`STATUS`, confirmed meetings appear
  in the calendar feed with a configurable `VALARM`, and updates are reflected
  in the digest and notify. Free-text meeting extraction and expanding
  recurring occurrences are open.

### 0.4 - Thinking surface

- [x] **K1 - Daily notes and templates.** One workflow, not two thin slices.
  Depends: digest, template storage, timezone rules. `M`. Exit: one click opens
  today; template fields validate; date navigation; digest link; DST tests.
- [x] **K2 - Block references and transclusion.** Depends: parser/chunk/links/
  rename and an ADR for block IDs. `L`. Exit: `^block-id` survives rename and
  link rewrite; embeds render; orphan embeds keep a quoted fallback; export
  works; no duplicate IDs. Clickable wikilinks, heading/block anchors, embeds,
  a missing-embed fallback, rename rewriting, HTML export and duplicate-ID
  suffixes are on `main`.
- [x] **K3a - Property table views.** Table, saved views, column selection
  and CSV. Depends: property schema. `M`. Exit: a saved view survives a reload;
  column prefs persist; CSV exports the visible columns.
- [x] **K3b - Board and calendar views.** Add board and calendar layouts over
  the same property schema. Depends: K3a. `L`. Exit: a board and a calendar save
  their layout and grouping and survive a reload.
- [x] **K4 - Vault hygiene and weekly review.** Duplicates, orphans, dead links,
  stale notes, unlinked mentions. Depends: proposals/links/entities. `S`. Exit:
  a 100-note vault report finds all seeded issues; accept/reject proposals; no
  silent writes. `engram weekly` writes a review note from the week's notes,
  tasks, stale facts, due reviews and health counts, and `engram serve` can do
  it automatically on Mondays.
- [ ] **K5 - Assisted linking and enrichment.** One slice, merging the old
  linking/enrichment duplicate. Depends: proposals, embeddings. `M`. Exit:
  20 proposals, precision >=0.7, daily cap, rejections remembered, cost budget,
  no auto-apply. Similarity-based link proposals, the daily cap and rejection
  memory are on `main`; precision evaluation and enrichment are open.

Canvas is deliberately not in 0.x. If promoted, it needs the JSON Canvas
format, a storage ADR, export, accessibility and a 2.0 slot.

### 0.5 - Agentic layer

- [ ] **A0 - Agent platform contract.** MCP over HTTP/SSE, token auth,
  read-only default, scoped write approval, audit, rate limits, versioned tool
  schema, trace/budget tables and `docs/agents.md`. Depends: auth, proposals,
  traces. `L`. Exit: a remote MCP client cannot write without approval; every
  tool call is audited; read-only client works; current stdio tools keep
  working. Streamable HTTP, bearer auth, server-level `ENGRAM_MCP_SCOPES`,
  `propose_note` approval, audit, rate limits, per-agent tokens with fact
  scopes, a daily call budget and `docs/agents.md` are on `main`; full trace
  tables are open.
- [ ] **A1 - Agent evaluation and traces.** Depends: A0 trace schema. `M`.
  Exit: 50 tasks/100 questions with task success, citation support, tool errors,
  cost, p50/p95 and injection canaries; fake-model deterministic gate plus a
  nightly real-model baseline; fail on >5% task-success drop or >20% cost rise;
  flake rate <2%.
- [ ] **A2 - Agentic ask behind a flag.** Plan -> search -> read -> verify ->
  answer. Depends: A0, A1, tool-calling provider. `L`. Exit: citation support
  >= deterministic baseline; task success >=70%; p95 <=2x deterministic; cost
  cap; max 6 tool calls; 0 injection canaries; fallback to deterministic path.
- [ ] **A3 - Narrow external connectors.** Zotero and web fetch first; email,
  calendar and Drive later. Depends: A0, connector framework, token storage.
  `L`. Exit: one search surface returns vault + Zotero + web results with
  provenance; cache and rate limits; egress allowlist.
- [ ] **A4 - Research to note.** Depends: A3 and the existing research runner.
  `M`. Exit: a scheduled external run writes a cited note or proposal to the
  inbox; dedupe; no silent writes. The delta over today's scheduled research is
  external sources and citations.
- [ ] **A5 - JiuwenSwarm experiment, isolated.** Depends: A0. `M`. Exit:
  compose recipe with no vault mount; one workflow writes one cited proposal;
  audit and cost recorded; removing the sidecar leaves engram intact. Kill
  criteria: >2x cost or no quality lift in 4 weeks.

### 0.6 - Agent memory

The full contract is in [`docs/agent-memory.md`](agent-memory.md). These slices
turn the vault into a scoped, auditable long-term memory.

- [ ] **M0 - Memory contract and storage ADR.** Record shape, two tiers
  (curated markdown + ephemeral SQLite), API and scope claims. `S`.
- [ ] **M1 - Memory API.** `remember`, `recall`, `why` with provenance. `M`.
  `remember`/`recall`/`why` over CLI, HTTP and Settings are on `main`, plus MCP
  `recall_memory` and approval-gated `remember_memory`; scopes and provenance
  beyond the note path and revisions are open.
- [ ] **M2 - Scopes and permissions.** User/project/session/agent scopes,
  read/write/admin, deny by default. Depends: A0. `M`. Per-agent MCP tokens
  with `read`/`propose`, fact scopes (`user`/`project`/`session`) and
  revocation are on `main`; read/write/admin modes are open.
- [ ] **M3 - Provenance and audit.** Runs, tool calls, events and approvals.
  `M`.
- [ ] **M4 - Explicit agent ingestion.** Summarized runs become memories; no
  raw transcripts. `M`.
- [ ] **M5 - Forget, TTL and supersede.** Tombstones, expiry, history. `M`.
  `forget` moves a curated fact to `.engram-trash` with a tombstone, `expires`
  hides a fact from recall/digest, and updates record `valid_from` +
  `supersedes` on `main`; decay is open.
- [ ] **M6 - Consolidation and decay.** Dedupe, merge proposals, salience,
  contradictions. Depends: K4. `L`. Annual decay, stale review, confirmation
  and same-scope duplicate merge are on `main`; salience and contradictions
  are open.
- [ ] **M7 - Memory quality eval.** Precision/recall, stale facts, leakage,
  approval bypass, cost. Depends: A1. `M`.
- [ ] **M8 - Memory inspector UI.** Extend U6 with scopes, provenance, edit,
  approve, merge and forget. `M`. Scopes, provenance, edit, merge, forget,
  stale confirmation and JSON export/import are on `main`; one-click approval
  of agent memory proposals from the inspector is open.
- [ ] **M9 - Multi-agent isolation.** Per-agent scopes and shared project
  memory. `L`.

### 1.0 - Trust and single-user scale

- [ ] **T1 - Git sync UX, not a new protocol.** Depends: ADR-0006. `L`. Exit:
  two devices edit offline, reconnect, see a conflict panel, lose no data;
  1,000 files/1 GB sync <5 min; index rebuilds. No CRDT. Branch/remote status,
  commit, ff-only pull, push and Sync now are on `main`; a visual conflict
  panel and offline queue are open.
- [ ] **T2 - Encrypted backup/remote.** Depends: T1, backup. `M`. Exit: clean
  machine restore; no plaintext in the remote; key recovery and rotation; threat
  model documented. Password-encrypted local backups (scrypt + AES-GCM), CLI,
  API and Settings restore are on `main`; remote upload, key recovery and
  rotation are open.
- [ ] **T3 - Tasks and reminders.** Depends: parser, scheduler, notification
  channel. `L`. Exit: markdown task model; due/recurrence; 09:00 local across a
  DST boundary; no duplicate reminders; complete state persists; ICS export.
  Annual memory reminders appear in the digest within seven days; open tasks
  accept `@due(YYYY-MM-DD)` and sort by due date; an iCalendar feed exports
  them and annual reminders, with a revocable feed token for calendar apps;
  `engram notify [--send]` prints or sends the short due list over Telegram,
  and Settings → Reminders schedules it inside `engram serve`. Repeat tasks
  use `@repeat(day|week|month)` and advance from the digest; time-of-day DST
  handling and native push are open.
- [ ] **T4 - Safe automations.** Depends: events, proposals. `M`. Exit:
  deterministic rules such as “tag -> propose/move/digest”; idempotent; dry-run
  diff; activity log; disable switch; no silent writes.
- [ ] **T5 - Extension API.** Depends: A0. `L`. Exit: an out-of-process view or
  tool ships without patching core; versioned API; permission tests; no
  arbitrary code in the server process.
- [ ] **T6 - Publish/export.** Depends: export. `M`. Exit: static read-only
  site/zip; no auth bypass; explicitly not multi-user collaboration.
  Revocable read-only single-note links and a whole-vault static-site zip are
  on `main`; custom domains and a hosted site are open.

**Minimum viable next six:** `C0`, `C1`, `C2`, `K1`, `K3`, `A0`. Everything
else can wait.

## Risk register

| Risk | Type | Mitigation |
|---|---|---|
| Durable-state drift: views/canvas/tasks/traces are not markdown | technical | Write the durable-state ADR before K3/K5/A0; test rebuild and export |
| Sync/E2E contradicts ADR-0006 | strategy | Git sync UX + encrypted backup; no custom CRDT; E2E only with a threat model and encrypted-index design |
| Agent uses a second index or its own memory | technical | Use engram MCP tools only; forbid vendor knowledge bases; task-scoped memory |
| MCP is stdio-only, no auth/approval/audit | security | Ship A0 before any agent write; read-only default; approval queue |
| openJiuwen requires Python <3.14 and heavy deps | dependency | Container/process adapter, not a core extra; pin versions; compatibility matrix |
| JiuwenSwarm is beta and architecturally moving | dependency | Keep it an experiment with kill criteria; pin a version; no product dependency |
| Extension/email/connector attack surface | security/privacy | Per-slice threat model; least-privilege scopes; token storage; egress allowlist; no hosted MX |
| Multi-user scope creep | product | Keep single-user; read-only publishing only; multi-user moves to 2.0 with a strategy shift |
| Agent eval is flaky or ignored | technical | Dataset + trace replay + fake-model gate + nightly real run; thresholds |
| Plan never finishes | product | Cut to the next six; measure weekly captures/imports/searches; kill unpicked epics |
| No telemetry means no learning | product | Local stats dashboard; opt-in export; never phone home |
| Memory poisoning from web/tool output | security | Treat retrieved text as data; approval for writes; source allowlist |
| Stale memory presented as current | product | `valid_until`, supersede chains, as-of recall, contradiction checks |
| Cross-scope memory leakage | security | Scope claims on every call; deny by default; leakage eval |
| Unbounded memory growth | product | TTL, salience decay, forget, retention policy |

## Metrics

Track locally, never by default telemetry:

- weekly captures, imports and reading saves;
- search success (click-through, zero-result rate);
- answer citation support and fallback rate;
- memory precision/recall, stale-fact rate, contradiction rate and cross-scope
  leakage (must be zero);
- agent task success, cost, p50/p95, tool errors, injection canaries;
- vault health (duplicates, orphans, dead links, stale notes);
- restore/backup drill success.

## Decisions (ADRs) needed

- durable state for views, canvas, tasks, comments, saved views, traces and
  approvals;
- capture canonicalization and URL dedupe;
- block ID syntax and rename behavior;
- sync/encryption (supersede ADR-0006 only with evidence);
- plugin/extension boundary and permissions;
- agent tool permissions and write classes (capture vs proposal vs admin);
- memory storage tiers, scopes and retention (see `docs/agent-memory.md`);
- import fidelity model;
- canvas format (only if promoted in 2.0).

## Agent platform integration

### What exists

- `openjiuwen` (`agent-core`) `0.1.21`, Apache-2.0, Python `>=3.11,<3.14`.
  Relevant modules: `core.retrieval`, `agent_teams`, `core.workflow`,
  `core.session`, FastMCP/MCP support. Its memory is moving to the separate
  `agent-memory` project, so treat `core.memory` as transitional.
- `workswarm` (`jiuwenswarm`) `0.2.9` beta, Apache-2.0. It is a multi-agent
  runtime/gateway with Gateway + AgentServer, a WebSocket E2A protocol, IM
  channels (Telegram/Slack/Discord/WeCom/DingTalk), cron, skills and HITL.
  Endpoint specifics change between releases; verify against the pinned version.
- engram MCP today: stdio only, four tools (`search_notes`, `ask_notes`,
  `read_note`, `write_note`), no auth, no approval, no `expected_sha` on writes.

### Modes

The memory contract, scopes, forgetting and evaluation are in
[`agent-memory.md`](agent-memory.md); the modes below consume it.

1. **Agent consumes engram (default).** Any MCP client gets the vault as tools.
   No coupling; engram remains the source of truth.
2. **Engram consumes agent-core (optional).** A container/process adapter, not
   a core dependency, behind `answers.agentic` / `research.agent`.
3. **JiuwenSwarm sidecar (experiment).** Isolated compose, no vault mount, a
   measured workflow, kill criteria.
4. **Embed the swarm (not recommended).** Duplicates process management, auth,
   storage and update surfaces.

### Non-negotiable rules

- Engram is the source of truth; agent memory is task-scoped and disposable.
- Agent writes go through the existing single write path with path validation.
- Capture to the inbox may be append-only and audited; changes to existing
  notes require approval (HITL).
- External model and tool calls stay explicit, logged and budgeted.
- No vendor retriever, knowledge base or memory becomes a second index.
- Apache-2.0 components keep their license and NOTICE obligations.
- The deterministic eval gate stays green; agent eval is a separate gate.

## Non-goals

- Real-time multi-user collaboration, comments and shared spaces in 0.x/1.x.
- A custom CRDT or a new sync protocol.
- Handwriting OCR.
- Hosted email/MX; email capture is opt-in IMAP.
- Native mobile apps; PWA plus iOS Shortcuts/widgets is the strategy.
- Cloud sync as a plaintext central store.
- Plugin marketplace before the extension API is stable.
- Canvas in 0.x; only a 2.0 decision with JSON Canvas.
- Telemetry, phone-home, multi-tenant SaaS, SSO, RBAC.
- Model training/fine-tuning, video understanding, meeting hardware.
- Raw transcript storage as memory by default; autonomous writes to existing
  notes; cross-user or cross-tenant memory.

## Milestones

- **0.2.x - UI parity:** U1 saved searches, U2 proposals, U3 history/trash,
  U4 property schema, U5 imports/restore, U6 memory/entities.
- **0.3 - Capture and first run:** C0-C5.
- **0.4 - Thinking surface:** K1-K5.
- **0.5 - Agentic layer:** A0-A5.
- **0.6 - Agent memory:** M0-M9.
- **1.0 - Trust and single-user scale:** T1-T6.

## How to update this document

1. Check an item only when its acceptance is demonstrable and tested.
2. Link the PR or ADR next to the checkbox when the item closes.
3. Move items between milestones only with a note in `CHANGELOG.md`.
4. Keep the “Already strong” list honest: remove anything that regresses.
5. When a competitor claim drives a slice, add the source and the date verified.
