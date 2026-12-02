# 0006 — Sync is git plus content hashes, not a CRDT

**Status:** accepted

## Context

The vault is markdown on disk. People use the app on one machine, sometimes
on two, and edit the same notes in Obsidian as well as in the web editor.

The 2026 default answer is a CRDT (Yjs, Automerge). It solves convergence for
concurrent edits to the same document. It does not solve authorization, and
it is a large amount of machinery for a personal archive.

## Decision

1. **Files are the unit of sync.** The vault is a git repository (the user's,
   not the app's). Anything that can sync git can sync the vault: a laptop,
   a server, a phone via a client.
2. **Writes carry a precondition.** The editor sends `If-Match: <sha>`; a
   mismatch returns `409 Conflict` with both versions, and the user chooses
   (keep mine, keep theirs, keep both). No silent overwrite.
3. **The index never syncs.** It is rebuilt locally from files on each
   machine. Two devices with different models still agree on the vault.
4. **Visible state.** Each note shows `synced / pending / conflict / failed`
   (S12.10); a spinner is not a state.

## Consequences

- No real-time co-editing. That is out of scope by design.
- Conflicts are explicit and rare, which is the correct trade for one user.
- `git` provides history, diffs and backup without us writing a protocol.
- If collaboration ever becomes a requirement, a CRDT can replace the write
  path without touching storage: the markdown file stays the boundary.

## Alternatives considered

- **Yjs/Automerge** — rejected: solves a problem this product does not have,
  and adds a sync server.
- **Last-write-wins** — rejected: it silently discards a real edit.
