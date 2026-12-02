# 0004 — No single-page app for the web UI

**Status:** accepted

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
