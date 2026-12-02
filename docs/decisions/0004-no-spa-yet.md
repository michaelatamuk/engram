# 0004 — No single-page app for the web UI

**Status:** superseded by [0005](0005-typescript-spa-with-a-build.md)

> Kept for the record. The constraint that produced it — a single artefact
> with no build step — still holds for `pip install`, but the GUI outgrew the
> no-build approach. See 0005 for the decision and the reasoning.

## Context

The product is retrieval, not interface. The real editor is Obsidian; the
web UI is a reader and a search box.

## Decision

Ship one static page served by the same Python process. No build step, no
node_modules, no second deployment.

## Consequences

- One artefact to install, run and deploy.
- No CORS, no version skew between frontend and backend.
- If a rich client is ever needed, the JSON API already exists; the SPA
  becomes a second client rather than a rewrite.
