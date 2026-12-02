# 0007 — Markdown is rendered in the browser, sanitised on every render

**Status:** accepted

## Context

The GUI shows notes, highlights and answers. Note content is user-authored
but not trusted: it arrives from imports, pasted pages and shared files.

Two ways to render: a Python renderer producing HTML on the server, or a
client-side renderer in the bundle.

## Decision

Render in the browser with **marked** (GFM) + **DOMPurify**, pinned and
bundled by Vite.

- The server stores markdown and never produces or caches HTML.
- Every render runs the sanitizer, including previews and answer text.
- No raw HTML passthrough by default.
- XSS fixtures live in `tests/fixtures/xss/`:
  `<img src=x onerror=...>`, `[x](javascript:...)`, `<script>`,
  `<iframe srcdoc=...>`, entity-encoded variants.
- The CSP (`default-src 'self'`) is the second line of defence, not the only
  one.

## Consequences

- One rendering implementation for editor preview, note view and search
  snippets.
- Markdown escaping bugs are testable in the browser and with unit tests.
- A sanitizer upgrade is a dependency bump, not a rewrite.
- The bundle grows by roughly 40 KB gzipped; accepted under the S7.14 budget.

## Alternatives considered

- **Server-side Python renderer** — rejected: two implementations once the
  editor previews locally, and a new dependency for GFM.
- **Trust the markdown** — rejected: imports and clips are foreign content.
