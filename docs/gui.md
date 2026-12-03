# GUI

## Shape

```
web/src/
├── main.tsx            mount
├── app.tsx             shell, global keys
├── router.ts           history router, shareable URLs
├── store.ts            signals: route, theme, toasts, palette, selection
├── api/                client + types mirrored by a Python contract test
├── views/              digest, search, note, notes, tags, timeline, graph,
│                       settings
├── components/         highlight, palette, help, toasts, markdown
└── styles/             tokens, base, app
```

One shell, eight routes. `pip install` ships the built `dist`; the server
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

## States

Every view has loading, empty and error states. Loading uses skeletons, not
spinners. Search announces the result count with `aria-live="polite"`.

## Budgets

| Asset | Budget | Current |
|---|---|---|
| JS | 150 kB gzip | 51.3 kB (+1.1 kB graph chunk) |
| CSS | 20 kB gzip | 3.5 kB |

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
