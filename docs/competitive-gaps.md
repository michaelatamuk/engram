# Competitive gaps and roadmap

This is a product audit, not a wish list. It records what engram already does
well, what other second-brain systems do that engram does not, and the order in
which those gaps are worth closing.

- **Current release:** `0.2.0` (local-first markdown, cited answers, reader).
- **Positioning:** the vault stays markdown; the index is disposable; answers
  must cite the vault; the agent layer is optional.
- **Rule:** a checkbox is closed only when its "done when" sentence is true and
  CI covers it.

## How to read this

- `- [x]` — already shipped and verified.
- `- [ ]` — open gap.
- `P0` — blocks daily use; `P1` — makes the product meaningfully better;
  `P2` — scale/collaboration, only after the core loop is strong.
- `S/M/L` — rough effort, not a schedule.

## Already strong

- [x] Markdown vault is the source of truth; SQLite can be deleted and rebuilt.
- [x] Hybrid retrieval: vectors + BM25 + RRF + optional rerank.
- [x] Answers with numbered citations and a citation-check pass.
- [x] Reader for articles and PDFs, highlights, highlight-to-note, spaced review.
- [x] Saved searches, scheduled research and a daily digest.
- [x] Typed properties, backlinks, graph, entities and mention memory.
- [x] CLI, Telegram, MCP server, HTTP API and a PWA.
- [x] Offline note cache/queue, PWA share target, single-user security defaults.
- [x] Deterministic evaluation gate for retrieval quality.

## Gap matrix

| Layer | Engram today | Common elsewhere | Priority |
|---|---|---|---|
| Capture | URL/CLI/Telegram/PWA share | browser clipper, native apps, OCR, email/meeting capture | **P0** |
| Knowledge model | properties, backlinks, page links | block refs, daily notes, views, templates, canvas | **P1** |
| AI | single-shot cited answers | agentic research, tools, external connectors, auto-enrichment | **P1** |
| Sync/collaboration | self-hosted single user | managed sync, CRDT, sharing, E2E, multi-user | **P2** |
| Workflow | digest and saved searches | tasks/reminders, calendar/email, automations, plugins | **P2** |
| Platform | CLI/API/MCP | extension API, plugin SDK, localization | **P2** |

## Plan slices

A slice is the smallest unit that ends with something demonstrable, tested and
documented. One slice = one branch/PR. IDs are stable for commits and issues.
Every slice must name its UI path or be explicitly operator-only; see
[UI exposure](#ui-exposure).

### 0.3 — Capture-first

- [ ] **C1 — Browser clipper.** Save a page or a selection with URL, title and
  tags. Exit: one click in Chrome/Firefox; the same URL updates instead of
  duplicating.
- [ ] **C2 — Phone capture.** PWA share target, quick-note screen and offline
  queue. Exit: share text/link while offline; it syncs when online.
- [ ] **C3 — Importers.** Notion export and Roam/Logseq JSON, on top of the
  existing Evernote/folder/Readwise paths. Exit: a sample corpus imports with
  links and tags intact.
- [ ] **C4 — OCR.** Screenshot/photo -> extracted text in a note or attachment
  index. Exit: a photo of a page is searchable.
- [ ] **C5 — Email/meeting capture.** Forward-to-inbox and meeting notes with
  participants and date. Exit: one email and one meeting become notes.

### 0.4 — Thinking surface

- [ ] **K1 — Block references.** Address and embed a paragraph across notes.
  Exit: a block link survives rename and appears in backlinks.
- [ ] **K2 — Daily notes.** Today note, template and date navigation. Exit: one
  click opens today and links into the digest.
- [ ] **K3 — Property views.** Table, board and calendar over typed properties.
  Exit: a saved view keeps filters and sort.
- [ ] **K4 — Templates.** Reusable meeting/book/project/person structures.
  Exit: create a note from a template in one step.
- [ ] **K5 — Canvas.** Place notes and excerpts spatially and connect them.
  Exit: drag, connect, persist and reopen a canvas.
- [ ] **K6 — Assisted linking.** Suggest links, tags and entities with
  accept/reject. Exit: suggestions land in the existing proposal queue.

### 0.5 — Agentic layer

- [ ] **A1 — MCP recipe.** Document the engram MCP tools and a minimal client.
  Exit: an agent searches, reads and writes a cited note.
- [ ] **A2 — Agentic ask.** Plan -> search -> read -> verify -> answer behind a
  flag. Exit: citation check passes and the deterministic path stays default.
- [ ] **A3 — Connectors.** Zotero + web fetch first, then email/calendar/Drive.
  Exit: one search surface returns vault and external results.
- [ ] **A4 — Research to note.** A saved search produces a cited note or
  proposal. Exit: one scheduled run writes to the inbox with sources.
- [ ] **A5 — Assisted enrichment.** Summaries, tags and link suggestions with
  approval. Exit: no silent vault writes; every change is reviewable.
- [ ] **A6 — Agent evaluation.** Traces, budgets and a repeatable suite. Exit:
  a separate CI gate with a recorded baseline.
- [ ] **A7 — JiuwenSwarm sidecar.** A compose recipe and one real workflow.
  Exit: the sidecar calls engram MCP and writes one cited note.

### 1.0 — Trust and scale

- [ ] **T1 — Sync and E2E.** Multi-device sync or a documented CRDT path, with
  encryption for notes and attachments. Exit: two devices converge without
  manual conflict handling.
- [ ] **T2 — Share and collaborate.** Read-only links, comments and shared
  spaces. Exit: a second person can read and discuss without editing.
- [ ] **W1 — Tasks and calendar.** Due dates, recurrence, reminders and a
  calendar surface. Exit: a task survives a week and fires a reminder.
- [ ] **W2 — Automations.** Rules such as "tag X -> run Y". Exit: one rule runs
  on capture and is visible in the activity log.
- [ ] **W3 — Plugin SDK and localization.** A stable extension point and a
  localized UI. Exit: an external view/tool ships without patching core.


## UI exposure

The web UI is the default client. A feature is not done when it is only
reachable from the CLI or HTTP API, unless it is explicitly operator-only
(`ingest`, `watch`, `telegram`, `mcp`, `serve`, `doctor`).

### Current matrix

| Feature | Web UI | HTTP API | CLI | Verdict |
|---|---|---|---|---|
| Capture text/link/file/voice | yes | yes | yes | done |
| Hybrid search + cited answer | yes | yes | yes | done |
| Bulk tag/move/delete + undo | yes | yes | — | done |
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

### UI parity slices

These close the gaps above. They come before or alongside the capture work,
because a feature nobody can reach is not a feature.

- [ ] **U1 - Saved searches UI.** Create, rename, remove, set frequency, run
  research and see only new results. Exit: the digest's saved list is editable
  and `research` can be triggered from the UI.
- [ ] **U2 - Proposal review UI.** List merge/link proposals, accept, reject and
  show contradictions. Exit: every proposal action is available without CLI,
  with the same undo/trash safety.
- [ ] **U3 - History and trash UI.** Revision list, diff/preview, restore a
  revision, list trash, restore from trash, restore a vault zip. Exit: a note
  deleted or edited by mistake is recoverable from the web UI.
- [ ] **U4 - Property schema UI.** Add, edit and remove property definitions,
  including type, options and scope. Exit: schema changes do not require
  editing `.engram/properties.json`.
- [ ] **U5 - Import and restore UI.** Evernote/folder/Readwise import plus vault
  restore, with progress and a dry-run summary. Exit: onboarding needs no CLI.
- [ ] **U6 - Memory/entities UI.** Entity list, salience, mentions and “what do
  I know about X” in a note or digest panel. Exit: memory is inspectable and
  correctable from the UI.

## Capture — P0

The second brain fails if capture is slower than forgetting.

- [ ] **Browser clipper.** Save a page, a selection or a highlight with title,
  URL, author and tags. References: Obsidian Web Clipper, Readwise, Notion Web
  Clipper. `M`
- [ ] **Mobile capture.** A share-sheet path that works offline, plus widgets or
  voice capture. References: Obsidian, Notion, Anytype, Mem. `L`
- [ ] **Image OCR.** Extract text from screenshots, photos and handwriting into
  a note or an attachment index. References: Evernote, Apple Notes, Notion AI.
  `M`
- [ ] **Email and meeting capture.** Turn a message or a call into a note with
  participants, date and action items. References: Granola, Fireflies, Notion
  Mail, Reflect. `L`
- [ ] **Importers.** Notion, Roam, Logseq and Apple Notes, in addition to the
  existing Evernote/folder/Readwise paths. References: Obsidian Importer. `M`

**Done when:** a new user can capture from a browser and a phone in under ten
seconds, and can import an existing PKM without losing links or attachments.

## Knowledge model — P1

Engram already indexes text; this milestone makes it a place to think.

- [ ] **Block references and transclusion.** Address a paragraph, embed it in
  another note, and keep the reference honest. References: Roam, Logseq, Tana.
  `L`
- [ ] **Daily notes as a first-class workflow.** A dated note, a calendar entry
  point, and a template. References: Obsidian, Roam, Mem. `M`
- [ ] **Views over typed properties.** Table, board, calendar and timeline over
  the existing property schema. References: Notion, Capacities, Anytype. `L`
- [ ] **Templates and note types.** Reusable structures for a meeting, a book, a
  project or a person. References: Notion, Tana, Capacities. `M`
- [ ] **Canvas / whiteboard.** Place notes and excerpts spatially and connect
  them. References: Obsidian Canvas, Heptabase, Logseq whiteboards. `L`
- [ ] **Automatic linking and enrichment.** Suggest links, tags and entities
  with a human accept step. References: Mem, Tana, Reflect. `M`

**Done when:** a user can move from a daily note to a block reference to a
property view without leaving the product.

## Agentic AI and retrieval — P1

The current answer path is a strong single-shot RAG. The next step is a
tool-using researcher that still cites the vault.

- [ ] **Agentic ask.** Plan → search → read → verify → answer, with the same
  citation contract. References: NotebookLM, Khoj, Reor, Glean. `L`
- [ ] **External connectors.** Zotero, email, calendar, Drive and the web behind
  one search surface. References: Glean, Notion AI. `L`
- [ ] **Web research that writes notes.** A saved search produces a cited note
  or proposal in the inbox, not a chat transcript. References: Perplexity,
  NotebookLM. `M`
- [ ] **Assisted enrichment.** Summaries, tags and link suggestions with an
  explicit accept/reject step. References: Notion AI, Mem. `M`
- [ ] **Multi-turn chat with tools.** History, follow-ups and tool calls, while
  keeping citations and verification. References: Mem, NotebookLM. `M`
- [ ] **Agent evaluation.** A deterministic core eval plus a separate,
  repeatable agent eval with budgets and traces. `M`

**Done when:** an agent can research, propose a note and pass the same citation
and privacy checks as the deterministic path.

## Sync, collaboration and trust — P2

- [ ] **Managed multi-device sync** or a documented CRDT path. References:
  Obsidian Sync, Anytype, Notion. `L`
- [ ] **Share links and published pages.** Read-only public notes or digests.
  References: Notion, Obsidian Publish, Craft. `M`
- [ ] **E2E encryption** for notes and attachments. References: Anytype,
  Standard Notes. `L`
- [ ] **Multi-user spaces and permissions.** References: Notion, Craft,
  Anytype. `L`
- [ ] **Comments and review.** A second person can discuss a note without
  editing it. References: Notion. `M`

**Done when:** two devices, or two people, can work without manual conflict
resolution and without trusting a central plaintext store.

## Workflow and platform — P2

- [ ] **Tasks with due dates, recurrence and reminders.** References: Todoist,
  Things, Notion, Reflect. `M`
- [ ] **Calendar and email surfaces.** References: Notion Calendar, Reflect. `L`
- [ ] **Automation rules.** “When a note gets tag X, run Y.” References: Tana,
  Notion automations, Zapier. `M`
- [ ] **Plugin SDK / extension API.** A stable way to add a view, a tool or a
  capture source. References: Obsidian, Logseq, Notion API. `L`
- [ ] **Template gallery.** References: Notion, Obsidian, Capacities. `S`
- [ ] **UI localization.** References: Notion, Obsidian, Anytype. `M`

**Done when:** a third party can extend engram without patching the core.

## Agent platform integration (openJiuwen / JiuwenSwarm)

Both projects are Apache-2.0 and can be useful, but not in the same way.

### What exists today

- `openjiuwen` (`agent-core`) is a Python agent SDK: `core.retrieval`
  (`AgenticRetriever`, `HybridRetriever`, `GraphRetriever`, knowledge bases),
  `core.memory` (long-term memory, graph extraction, dreaming),
  `core.multi_agent` (teams and team runtime), `core.workflow`, `core.session`
  (checkpoints, streaming), and FastMCP/MCP support.
- `jiuwenswarm` (`workswarm`) is a multi-agent runtime and gateway: a FastAPI
  server (`/api/v1/chat`, `/api/v1/chat/completions`, SSE events,
  `/api/v1/agents/list`), channels for Telegram/Slack/Discord/WeCom/DingTalk,
  cron, skills, HITL and tool permissions.
- engram already exposes MCP tools: `search_notes`, `ask_notes`, `read_note`,
  `write_note`.

### Compatibility constraints

- `openjiuwen` `0.1.21` requires Python `>=3.11,<3.14`; the current engram
  environment can be 3.14, so a hard dependency is not acceptable.
- Its dependency set is heavy (SQLAlchemy, Milvus/Chroma, transformers,
  OpenTelemetry, FastMCP). Engram's core should stay lightweight.
- `workswarm` supports Python `<3.15` but is a beta and brings a large runtime.
- Both are Apache-2.0, compatible with engram's MIT license, but the operational
  and privacy surface grows with every extra service.

### Recommended modes

1. **Agent consumes engram — start here, no coupling.**
   Mount `engram mcp` in openJiuwen or JiuwenSwarm; the agent gets the vault as
   tools. Add a `docs/agents.md` recipe and a smoke example.
   - [ ] Document the MCP tool contract and a minimal client example.
   - [ ] Add an end-to-end example: agent searches, reads, asks and writes a
     cited note into the inbox.
2. **Engram consumes agent-core — optional, behind a flag.**
   Add an extra such as `engram[agent]`, pin a compatible `openjiuwen` range,
   and route only `answers.agentic` / `research.agent` through it. Keep the
   deterministic path as the default and the fallback.
   - [ ] Define the adapter boundary in `application/retrieval/answers.py`.
   - [ ] Add a feature flag and a model/tool budget.
   - [ ] Keep citation verification mandatory.
3. **JiuwenSwarm as a research/capture sidecar — best value for the effort.**
   Run it next to engram and let it call the engram MCP server or HTTP API for
   web research, digest enrichment, contradiction/link proposals and
   multi-channel capture. Do not copy the vault into the swarm.
   - [ ] Add a compose/recipe for engram + JiuwenSwarm.
   - [ ] Route one real workflow: saved search → web research → cited note.
   - [ ] Route one capture workflow through an existing IM channel.
4. **Embed the swarm in engram — not recommended.**
   It duplicates process management, auth, storage and update surfaces that
   engram already owns.

### Non-negotiable rules

- Engram stays the source of truth; agent memory is task-scoped and disposable.
- Agent writes go through the existing single write path, with path validation.
- Tool executions that change the vault need approval (HITL), not silent writes.
- External model calls stay explicit, logged and budgeted; no hidden egress.
- The deterministic eval gate stays green; agent eval is a separate gate.

## Non-goals

- A Notion-style multi-user database with formulas and permissions.
- A plugin marketplace before the core loop is daily-use.
- Meeting hardware or a general-purpose chat product.
- Replacing markdown or SQLite with an agent memory store.

## Milestones

- **0.2.x — UI parity:** saved searches, proposals, history/trash, property
  schema, imports/restore, memory/entities.
- **0.3 — Capture-first:** browser clipper, mobile capture, importers, OCR.
- **0.4 — Thinking surface:** block refs, daily notes, property views,
  templates.
- **0.5 — Agentic layer:** optional agent-core adapter, JiuwenSwarm sidecar,
  external connectors, agent eval.
- **1.0 — Trust and scale:** sync/E2E, sharing, collaboration, plugin API.

## How to update this document

1. Check an item only when its "done when" is demonstrable and tested.
2. Link the PR or ADR next to the checkbox when the item closes.
3. Move items between milestones only with a note in `CHANGELOG.md`.
4. Keep the "Already strong" list honest: remove anything that regresses.
