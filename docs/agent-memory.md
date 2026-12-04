# Agent memory

Engram is a **curated long-term memory** for agents, not their working memory.
This document defines the memory contract, the storage decision, the permission
model and the slices that turn the current vault tools into a product-grade
memory layer.

- **Status:** design + plan.
- **Depends on:** A0 (agent platform contract), A1 (agent evaluation), U6
  (memory inspector), K4 (vault hygiene).
- **Principle:** the vault remains the human source of truth; agent memory is
  explicit, scoped, auditable and reversible.

## What "memory" means here

| Layer | Owner | Engram |
|---|---|---|
| Working memory | the agent runtime | no |
| Long-term semantic / episodic | engram | yes, as an external store |
| Procedural memory | skills / prompts / runtime | no |

A memory record is a short, attributable statement, not a chat transcript.

## Memory record

```json
{
  "id": "mem_01J...",
  "kind": "fact",
  "scope": {"type": "project", "id": "engram"},
  "subject": "deployment",
  "content": "engram runs behind an authenticated tunnel",
  "source": {"type": "note", "path": "projects/engram.md"},
  "provenance": {"run_id": "run_...", "tool_call_id": "call_..."},
  "confidence": 0.9,
  "salience": 0.7,
  "valid_from": "2026-12-03",
  "valid_until": null,
  "expires_at": null,
  "status": "active",
  "supersedes": null,
  "superseded_by": null,
  "created": "2026-12-03T10:00:00+00:00",
  "updated": "2026-12-03T10:00:00+00:00",
  "hash": "sha256:..."
}
```

Kinds: `fact`, `preference`, `episode`, `decision`, `task`, `entity`.
Scopes: `user`, `project`, `session`, `agent`.
Statuses: `active`, `superseded`, `forgotten`, `proposed`.

## Storage decision (ADR candidate)

Two tiers, because a conversation log and a curated fact have different
lifetimes:

1. **Curated memory is markdown.** A durable record is a note under
   `memory/<scope>/<id>.md` with the fields above in front matter. It is
   readable, diffable, exportable and survives engram. The SQLite index is
   derived.
2. **Ephemeral memory is SQLite.** Session scratchpads, intermediate steps and
   approval queue rows have TTLs and never enter the vault unless promoted.
3. **A single API hides the tiers.** `remember` chooses the tier from the
   request; `promote` turns an ephemeral record into a curated note; `forget`
   tombstones and, for curated memory, moves the note to `.engram-trash`.

No raw transcripts by default. A transcript can be summarized into memories
only through an explicit, auditable call.

## Current implementation (M1-lite)

A first, single-user slice is on `main`:

- `engram remember "My birthday is July 30." --on 07-30` writes
  `memory/<key>.md` with `type: memory`, `key`, `subject`, `scope`, `created`,
  `source: user`, `tags: [memory]`, an optional `remind: MM-DD` and an
  optional `expires: YYYY-MM-DD`; `scope` is `user`, `project:<id>` or
  `session:<id>`;
- `engram recall "birthday"` searches the vault and limits results to
  `memory/`; an empty query lists all facts;
- `POST /api/memory/remember`, `GET /api/memory/recall`,
  `GET /api/memory/why`, `GET /api/memory/stale`,
  `POST /api/memory/confirm`, `GET /api/memory/duplicates` and
  `POST /api/memory/merge` expose the same; `stale` lists facts untouched for
  a year, `confirm` resets their decay clock, and duplicates can be merged
  with a tombstone reason;
- `forget` writes a durable tombstone with an optional reason; `why` returns
  the tombstone, and `remember --revive` lifts it;
- MCP exposes `recall_memory` read-only (with an optional scope); over HTTP
  `remember_memory` creates a pending `memory` proposal and
  `propose_forget_memory` creates a `memory_forget` proposal; per-agent tokens
  with `read` / `propose` and fact scopes gate the tools and facts;
- **Settings → Memory → Personal facts** has Remember, Recall, Why, Forget,
  Review stale and Find duplicates controls, and shows each fact's strength.

`forget` moves the note to `.engram-trash` and leaves a tombstone; it is
recoverable only with `remember --revive`. An annual `remind` appears in the
digest within seven days; `expires` hides a fact from recall and the digest
while `why` keeps its provenance. Updating a fact records `valid_from` and a
`supersedes` SHA, so `why` shows the chain. Every fact stores `confirmed` and
`confirmations`; `strength` halves every 180 days and facts untouched for a year
appear under `engram recall --stale` / `GET /api/memory/stale`, where
`engram confirm KEY` or `POST /api/memory/confirm` resets the clock. Provenance,
scopes and approval-gated agent writes are shipped; trace tables remain M2–M5.

## API and MCP tools

HTTP (behind A0 auth and scopes):

```text
POST /api/memory/remember   {kind, scope, subject, content, source, ttl?}
POST /api/memory/recall     {query, scope?, kinds?, limit?, as_of?}
POST /api/memory/forget     {id, reason}
GET  /api/memory/why        ?id=
POST /api/memory/promote    {id}
```

MCP adds `remember`, `recall`, `forget` and `why` next to the existing
`search_notes`, `ask_notes`, `read_note` and `write_note`.

Every write is one of:

- **capture** — append-only, may be automatic, always audited;
- **proposal** — changes an existing note or memory, requires approval;
- **admin** — forget/merge/restore, requires approval and leaves a tombstone.

## Scopes and permissions

- A token carries `scope` claims and a `read` / `write` / `admin` mode.
- Read-only is the default; write requires an approval policy.
- `session` scope expires with the run; `project` and `user` scopes are durable.
- A multi-agent deployment gets one scope per agent plus shared project scopes.
- Cross-scope recall is denied unless the token explicitly unions the scopes.
- Every recall returns the scope it read, so the caller can explain access.

## Consolidation and forgetting

- **Dedupe:** hash and subject match first, then semantic similarity.
- **Merge:** duplicate or near-duplicate records become a merge proposal; a
  human accepts or rejects it.
- **Supersede:** a newer fact can mark an older one `superseded`, keeping the
  history and the source.
- **Decay:** salience drops with age and disuse; `expires_at` hides a record
  from `recall` but keeps it for audit.
- **Contradictions:** the existing contradiction check becomes a memory
  quality signal, not an automatic deletion.
- **Forget:** tombstone, move curated notes to trash, never silently rewrite.

## Provenance and audit

Tables: `agent_runs`, `tool_calls`, `memory_events`, `approvals`,
`memory_records` (index), `memory_scopes`.

Every record answers: who wrote it, from which note or run, with which tool,
under which scope, and what it superseded.

## Evaluation

Dataset: labelled facts, preferences, episodes, stale facts and contradictory
pairs.

Metrics:

- recall precision / recall;
- stale-fact rate;
- contradiction rate;
- citation support for answers that used memory;
- cross-scope leakage (must be zero);
- write approval bypass (must be zero);
- cost and p50/p95 latency.

Gate: a deterministic fake-model suite plus a nightly real-model run; fail on
a >5% precision drop, any leakage, or a >20% cost increase.

## UI

Extend U6 into a memory inspector:

- filter by scope, kind, status and source;
- show provenance, confidence, salience and supersedes chain;
- edit, approve, merge, forget, restore;
- show pending approvals and recent agent runs;
- never show another scope's records.

## Plan slices

- [ ] **M0 - Memory contract and storage ADR.** Define the record, the two
  tiers, the API and the scope claims. Exit: ADR accepted; OpenAPI and MCP tool
  schemas drafted; no storage code yet. `S`.
- [ ] **M1 - Memory API.** `remember`, `recall`, `why` over curated notes and
  SQLite; read-only recall. Depends: M0. Exit: a record round-trips with
  provenance; recall returns scope and source; no transcript storage. `M`.
- [ ] **M2 - Scopes and permissions.** Token claims, read/write/admin modes,
  scope union rules. Depends: A0, M1. Exit: a read-only token cannot write; a
  project token cannot read another project. `M`.
- [ ] **M3 - Provenance and audit.** Runs, tool calls, memory events and
  approvals. Depends: A0, M1. Exit: every write and recall has an audit trail
  with run id and source. `M`.
- [ ] **M4 - Explicit agent ingestion.** A tool that turns a summarized run into
  memories; no raw transcripts. Depends: M1, M3. Exit: one agent run produces
  cited memories; the transcript itself is not stored. `M`.
- [ ] **M5 - Forget, TTL and supersede.** Tombstones, expiry, supersede chains.
  Depends: M1, M3. Exit: expired memory disappears from recall but remains in
  audit; forget is reversible from trash. `M`.
- [ ] **M6 - Consolidation and decay.** Dedupe, merge proposals, salience
  decay, contradiction signals. Depends: M1, M5, K4. Exit: duplicate records
  merge only after approval; stale facts are visible in the inspector. `L`.
- [ ] **M7 - Memory quality eval.** Precision/recall, stale facts,
  contradictions, leakage, approval bypass, cost. Depends: A1, M1-M6. Exit:
  the gate runs in CI; zero leakage and zero approval bypass. `M`.
- [ ] **M8 - Memory inspector UI.** Extend U6 with scopes, provenance, edit,
  approve, merge, forget and runs. Depends: M1-M5. Exit: every memory action is
  available without CLI. `M`.
- [ ] **M9 - Multi-agent isolation.** Per-agent scopes, shared project scopes,
  audit separation. Depends: M2, M3, M8. Exit: two agents cannot read each
  other's session scope; shared project memory is explicit. `L`.

## Non-goals

- Raw chat transcript storage by default.
- Autonomous writes to existing notes without approval.
- Cross-user or cross-tenant memory.
- Replacing the agent's working memory or context window.
- A vendor memory runtime as a core dependency.
- Unbounded retention without TTL or a forget path.

## Risks

| Risk | Mitigation |
|---|---|
| Memory poisoning from web/tool output | Treat retrieved text as data; approval for writes; source allowlist |
| Stale facts presented as current | `valid_until`, supersede chains, as-of recall, contradiction checks |
| Cross-scope leakage | Scope claims on every call; deny by default; leakage eval |
| Unbounded growth | TTL, salience decay, forget, retention policy |
| Transcript privacy | Summaries only; redaction; opt-in capture |
| Vendor lock-in | Markdown curated tier, export, no vendor memory store |

## Open decisions

- Does `recall` search curated notes only, or also ephemeral session memory?
- Is `project` scope derived from vault folders or an explicit label?
- Who approves a memory write when no human is online?
- How long are agent runs and tool calls retained?
- Is `memory/` a reserved vault folder or a hidden `.engram/memory/` tier?

Each becomes an ADR before M1 ships.
