# 0005 — TypeScript SPA with a build step

**Status:** accepted (supersedes 0004)

## Context

0004 chose one static page with no build step, on the grounds that the
product is retrieval and the real editor is Obsidian. That was right for a
search box.

The planned GUI is not a search box: an editor with conflict handling, a
graph explorer, streaming answers with passage anchoring, annotations, a PWA
with offline capture. Five slices, and the estimate is well past 5 000 lines.

At that size the no-build rule stops paying:

- **Types.** Plain JS with JSDoc was the fallback. It works, but the
  ergonomics at 5k+ lines (generics, discriminated unions, refactors) cost
  more than a build does.
- **Assets.** Hashing, code splitting and tree shaking are not optional once
  the app has a graph view and a markdown renderer.
- **Testing.** A TS test runner (Vitest) is the natural companion; `node --test`
  plus a TS loader is a home-made toolchain.

## Decision

The web client lives in `web/` as its own package: **Vite + TypeScript +
Preact + signals**.

- `npm run dev` — Vite dev server with a proxy to the Python API.
- `npm run build` — emits `web/dist/` with hashed assets.
- `npm run typecheck` — `tsc --noEmit`, strict.
- `npm run test` — Vitest.

`web/dist/` is **not committed**. It is produced in CI and shipped inside the
wheel, so `pip install engram` still needs no Node. `dist/` is package data.

## Consequences

- The Python package stays a single install; only building from a clone needs
  one `npm ci && npm run build`.
- Two toolchains, two lockfiles, and a CI job that can fail independently.
- Docker becomes multi-stage: `node` builds, `python` runs.
- The "one artefact" promise now means "one artefact at install time", not
  "no build anywhere".
- `core`, `store`, `providers`, the CLI and MCP are untouched.

## Alternatives considered

- **Vanilla JS + JSDoc + `tsc --noEmit`** — rejected: keeps the repo
  build-free but gives up TS ergonomics at the exact size where they matter.
- **React** — rejected: ecosystem and weight we do not need for one user.
- **Lit / web components** — viable, rejected only for JSX familiarity.

## Reversal trigger

If the client ever needs a second deployment target or a server-rendered
fallback becomes the primary path, revisit. Until then, this stands.
