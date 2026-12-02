# 0008 — Configuration: one schema, three sources, plain language

**Status:** accepted

## Context

The product must be configurable in as many places as possible, and the GUI
is meant for people who do not read documentation. Environment variables are
excellent for containers and CI and terrible as the only interface: they are
invisible, case-sensitive, and their names leak jargon.

Secrets make it worse: an API key in an environment variable is fine on a
server and awkward on a laptop.

## Decision

**Three sources, one schema.**

1. **Defaults** live in code.
2. **`settings.toml`** lives in `ENGRAM_HOME`. The GUI writes it; it is the
   user's file.
3. **Environment variables** override the file. A value set that way is
   shown in the GUI as locked, with a plain reason.

Precedence is `defaults < settings.toml < environment`.

A single registry in code declares every setting: type, default, range,
group, level (`simple` / `advanced`), whether it needs a restart, a human
label and a one-sentence help string. The CLI, the JSON API, the GUI and the
docs are all generated from it, so a setting cannot exist in one place and be
missing in another.

Secrets are stored in `settings.toml` with `0600`, are write-only over the
API, and are never logged or returned.

## Consequences

- The GUI can expose everything without inventing a second configuration
  model.
- Changing a setting is one file write, not a database migration.
- Environment variables still win, so containers and CI are unaffected.
- Every new setting costs one registry entry, and the docs and UI follow
  automatically.
- A settings change can require a reindex; the GUI must say so before saving
  (S11.11).

## Plain language

The registry carries the human label, not just the technical name. The UI
shows the label; the technical name is available behind "What does this
mean?". A lint test rejects banned terms ("embedding", "BM25", "chunk") in
primary copy (S11.10).

## Alternatives considered

- **Environment only** — rejected: not editable by the target user.
- **Store settings in SQLite** — rejected: the index is disposable by design
  (ADR-0001); configuration must survive a rebuild.
- **One file per section** — rejected: more files to lose, no benefit.
