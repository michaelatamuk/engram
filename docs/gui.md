# GUI

See [GUI 2026 redesign specification](gui-2026-redesign.md) for the detailed
target palette, layout, Search/Ask composer and all required PWA changes.

## Shape

```
web/src/
├── main.tsx            mount
├── app.tsx             shell composition, routing switch
├── router.ts           history router, shareable URLs
├── store.ts            signals: route, theme, toasts, palette, selection
├── hooks/              stateful view controllers (note, settings, search,
│                       reader, pdf document, capture, drop zone, app shell)
├── api/                client + types mirrored by a Python contract test
├── views/              digest, search, note, notes, tags, timeline, graph,
│                       settings, reading, reader, highlights, review
├── components/         feature folders, one per surface:
│                       app/ (header, nav, palette, palette-commands,
│                       help, toasts), answer/ (panel, use-answer,
│                       sources, source), note/ (editor, sidebar),
│                       search/ (controls, results, sidebar),
│                       reader/ (body, highlights, toolbar, pdf/),
│                       settings/, capture/, common/
└── styles/             tokens, base, app
```

Views stay thin: hooks own signals, effects and actions, while components
render the sections. `note.tsx`, `settings.tsx`, `search.tsx`, `reader.tsx`,
`digest.tsx`, `graph.tsx` and `app.tsx` follow that split. `digest.tsx` loads
through `hooks/use-digest.ts` and renders `components/digest/sections.tsx`;
`graph.tsx` keeps the ring math in `lib/graph-layout.ts` and the SVG and
neighbourhood panel in `components/graph/`. `reader/pdf/reader.tsx` is a thin composition:
`use-pdf-document` owns the lazy PDF.js runtime, loading and failures,
`reader/pdf/page.tsx` composes one page, `reader/pdf/use-page-render.ts` owns
its visibility and width observers plus the canvas/text-layer effect,
`reader/pdf/selection.ts` maps DOM selections to normalized rects and offsets,
and `reader/pdf/overlay.tsx` draws the normalized highlight rects.

One shell, twelve routes. `pip install` ships the built `dist`; the server
falls back to `index.html` for extension-less paths, so client routes survive
a reload. The graph view is a separate chunk, fetched on first visit.

## Tokens

| Token | Light | Dark | Use |
|---|---|---|---|
| `--ink` | `#1A1A1A` | `#EDE9E1` | text, outlines |
| `--paper` | `#F7F5EF` | `#141311` | background |
| `--card` | `#FFFFFF` | `#1D1B18` | surfaces |
| `--amber` | `#E0A33E` | same | fills, marks, active dot |
| `--accent-text` | `#8A5A12` | `#F0C066` | links, citation chips, selection |
| `--muted` | `#6F6A60` | `#9A948A` | metadata |
| `--line` | 9% ink | 10% ink | borders |

Amber is never used for text on paper: it fails contrast. `--accent-text` is
the contrast-safe variant, and the only colour used for text.

Spacing is a 4 px scale (`--space-1` … `--space-6`), radius 10/16 px, motion
160 ms `cubic-bezier(.2,.7,.3,1)`, all animations disabled under
`prefers-reduced-motion`.

## Settings

`settings.toml` in `ENGRAM_HOME` is the file behind the Settings page. A single
registry (`src/engram/config/registry/`) supplies the type, range, group,
level, restart flag, label and help used by the CLI, API and GUI, so the three
cannot drift. Defaults < file < environment; environment values appear as
locked and explain why. The page starts in Simple mode with ten everyday
choices; Advanced adds eight searchable groups, technical names behind "What
does this mean?", current defaults, per-control reset and an impact sentence
before re-analysis. Secrets are write-only and never returned by the API.

## Offline and install

When `ENGRAM_PWA` is on (the default) and the page is served over HTTPS or
localhost, the built client registers a versioned service worker. The shell is
precached; a new build offers **Reload**, never swaps under an open page. The
manifest supplies 192/512/maskable icons, a standalone display mode and a share
target (`POST /share`, multipart title/text/url). The last opened notes are
cached in IndexedDB for reading only; search still needs the server. Captures
and edits made while offline wait in an IndexedDB queue and flush on reconnect.
A note shows `pending`, `conflict` or `failed` with a resolution panel; nothing
is overwritten silently.

## Keyboard

| Key | Action |
|---|---|
| `Ctrl` / `Cmd` + `K` | Command palette |
| `Ctrl` / `Cmd` + `Shift` + `N`, or `Alt` + `N` | Quick capture |
| `/` | Jump to search |
| `j` / `k` | Move through results |
| `Enter` | Open the selected result |
| `?` | Shortcut help |
| `Esc` | Close overlays |

The palette traps Tab inside itself, restores focus to whatever opened it,
and searches the vault as you type (150 ms debounce, top five).

## Plain-language dictionary

| In the interface | Instead of |
|---|---|
| smarter ranking | reranking / cross-encoder |
| how meaning is compared | embedding model |
| exact word matching | BM25 |
| passage | chunk |
| search data | index (except "auto-index", which people asked for) |
| answer model | LLM |
| notes folder | vault path |

Primary labels and help text avoid the right-hand column. The technical name is
available behind "What does this mean?" and in `engram config list`. A test in
`tests/unit/test_settings_registry.py` fails the build if a banned term appears
in primary copy.

## States

Every view has loading, empty and error states. Loading uses skeletons, not
spinners. Search announces the result count with `aria-live="polite"`.

## Budgets

| Asset | Budget | Current |
|---|---|---|
| JS | 150 kB gzip | 60.5 kB (+1.1 graph, +2.8 PWA client) |
| CSS | 20 kB gzip | 4.8 kB |

`npm run size` fails the build above budget and runs in CI after
`npm run build`.

## Recorded audit

Lighthouse on the digest page, 2026-12-03, local build:

| Category | Score |
|---|---|
| Accessibility | 1.00 |
| Best practices | 1.00 |
| SEO | 1.00 |

## Plain language

The interface never says "embedding", "BM25" or "chunk". The dictionary lives
here so it stays consistent: ranking → "smarter ranking", embedding model →
"how meaning is compared", passage → the unit shown in counts, index →
"search data".
