# Memory

The index answers "what is in the vault". Memory answers "what did it say,
when, and about what".

This page covers **entity memory inside the vault**. The agent-facing memory
contract — scopes, `remember`/`recall`/`forget`, approvals, retention and the
M0–M9 slices — is in [`agent-memory.md`](agent-memory.md).

## What is stored

| Table | Holds | Keyed by |
|---|---|---|
| `events` | `note.added`, `note.updated`, `note.removed` with a timestamp | path |
| `entities` | canonical lowercase name, display form, salience, pin | name |
| `mentions` | entity × path, plus a snippet and a date | path |

All three are **durable**: they reference paths, never chunk ids, so
`engram reset` and a full rebuild leave them intact (ADR-0001).

## Extraction

Deterministic by default:

- front matter tags;
- multi-word capitalised phrases (`Banana Protocol`), with a leading article
  stripped; single capitalised words are ignored on purpose, because every
  sentence starts with one;
- alias keys that appear in the text.

`ENGRAM_ENTITIES=llm` asks the chat model instead, one name per line. If the
call fails or returns nothing usable, the rules run as a fallback.

Precision is measured, not assumed:

```bash
engram entities --eval eval/entities.yaml
# precision 1.00  recall 1.00  over 20 cases
```

The command exits non-zero below 0.8 precision.

## Salience

```
salience = recency × mentions × pin
recency  = 0.5 ** (days since the newest mention / 90)
pin      = 2 if the entity is pinned, else 1
```

It is stored, not recomputed per query, and refreshed whenever a mention
changes. `ENGRAM_SALIENCE=on` adds a small ranking bonus; it is off by default
because it trades freshness for relevance and needs its own eval before it
can be trusted.

## Commands

```bash
engram entities --rebuild        # re-extract everything from the vault
engram entities --limit 20       # top entities by salience
engram memory "atlas search"     # the timeline for one entity
engram entities --eval eval/entities.yaml
```

## Limits

- Mentions are per file, not per sentence; the timeline points at a note.
- No contradiction detection yet (S5.5).
- Entity merges are proposed, never automatic (ADR-0010).
