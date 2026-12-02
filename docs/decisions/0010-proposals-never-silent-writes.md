# 0010 — Proposals, never silent writes

**Status:** accepted

## Context

The category moved from "you write, AI searches" to "AI assembles, you
approve" (Tana proposals, Mem auto-organization, Fabric self-writing docs).
That is genuinely useful: people do not maintain structure by hand.

It is also the fastest way to destroy trust. A model that silently merges two
notes, rewrites a tag, or deletes a duplicate is wrong often enough that the
owner stops believing the archive.

## Decision

Every AI-derived mutation is a **proposal** with evidence, and nothing is
applied without an explicit accept.

- Proposals cover: tags, links, merges, entity merges, and note splits.
- Each proposal stores: the proposed change, the evidence (source passages),
  the model and version, the timestamp.
- Accepting is one click; rejecting is one click and is remembered, so the
  same suggestion is not repeated.
- Rejections are also evidence: they train the alias map and the prompt.
- Accepted proposals are reversible: the previous state is preserved in the
  revision history (S5.4).
- There is no "auto-apply" switch in v1. If one is ever added, it must be
  per-proposal-type, reversible, and off by default.

Highlights and explicit user actions are not proposals — the user already
decided.

## Consequences

- The archive stays predictable; a wrong suggestion costs one click, not a
  lost note.
- The "it fills itself" feeling arrives, but through a review queue rather
  than through surprises.
- A queue that is too noisy is a failure mode: proposals must be ranked,
  batched and capped per day (risk noted in the roadmap).

## Alternatives considered

- **Auto-apply with undo** — rejected: undo does not restore trust once a
  merge has been seen.
- **No AI structure at all** — rejected: hand-maintained links decay into
  nothing, which is why most personal wikis die.
