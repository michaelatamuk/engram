# GUI 2026 redesign specification

Status: design + implementation plan. Some items are already shipped; the
rest is a specification for the next GUI slices.

Scope: the whole web client (`web/src/`), the built `dist`, and the installed
PWA shell.

## 1. Principles

The target is not "glassmorphism" or decoration. The target is a quiet,
content-first command center:

- **content first** — notes, answers and sources dominate; chrome recedes;
- **tonal depth** — layered warm surfaces instead of a field of identical cards;
- **one accent** — amber marks focus, selection and links; it never becomes
  decoration;
- **one composer** — search and ask are modes of the same input;
- **contextual panels** — the inspector appears when there is something to
  inspect;
- **keyboard first** — command palette, result navigation, focus return;
- **accessible by default** — contrast, reduced motion, 200% zoom, visible focus;
- **fast** — skeletons, no layout jumps, small bundles, restrained motion.

Non-goals: glass everywhere, neon gradients, dark patterns, a custom title bar
on every platform, infinite dashboard cards.

## 2. Already shipped

These changes are on `main` and are already reflected in tests:

- route-aware browser title via `routeTitle()` in `web/src/router.ts`;
- short page label via `routeLabel()` in the same file;
- app mark in the header;
- page context next to the mark (`engram · Search: atlas` in a browser);
- in installed PWA (`display-mode: standalone` / `minimal-ui`) the word
  `engram` is hidden; the system title bar owns app identity and the header
  shows only the mark plus the current page;
- favicon, 192/512/maskable icons, apple touch icon and manifest are served by
  the FastAPI static routes;
- Playwright coverage in `web/e2e/titles.spec.ts`;
- unit coverage in `web/src/router.test.ts`.

Relevant files:

```text
web/index.html
web/src/app.tsx
web/src/router.ts
web/src/components/app/header.tsx
web/src/styles/app/01-shell.css
web/e2e/titles.spec.ts
web/vite.config.ts
```

## 3. Current assessment

The visual language is in the correct family (warm paper, near-black ink,
amber accent), but the system is incomplete:

- `--paper #F7F5EF` and `--card #FFFFFF` are too close; surfaces do not read as
  layers;
- amber is mostly decorative, not a consistent interaction color;
- there are no semantic success/warning/danger tokens;
- muted text and metadata are inconsistent;
- search results are cards with debug metadata at the same visual weight as
  the title;
- the permanent right rail looks like a utility dashboard;
- the sidebar uses decorative dots and a theme toggle as a nav item;
- the status bar exposes developer data (`5 files · 11 passages · hash:...`)
  in the main UI;
- dark mode is an inversion of the light palette, not a separately tuned one.

## 4. Color system

### 4.1 Current

| Token | Light | Dark | Use |
|---|---|---|---|
| `--ink` | `#1A1A1A` | `#EDE9E1` | text |
| `--paper` | `#F7F5EF` | `#141311` | background |
| `--card` | `#FFFFFF` | `#1D1B18` | surfaces |
| `--amber` | `#E0A33E` | same | fills, marks |
| `--accent-text` | `#8A5A12` | `#F0C066` | links, active |
| `--muted` | `#6F6A60` | `#9A948A` | metadata |
| `--line` | 9% ink | 10% ink | borders |

### 4.2 Proposed tokens

Light:

```css
--bg:        #F3EFE6;  /* page */
--surface:   #FBF9F4;  /* card, row, panel */
--surface-2: #ECE5D8;  /* hover, inset, selected-soft */
--surface-3: #E4DACA;  /* overlays, pressed */
--ink:       #171614;  /* primary text */
--muted:     #686157;  /* metadata, still >= 4.5:1 */
--line:      #DDD3C3;  /* visible but quiet borders */
--accent:    #C87922;  /* primary action */
--accent-text:#8A4F12; /* links and text on paper */
--accent-soft:#F4E2C4; /* highlight, chip, focus-soft */
--success:   #2F7D57;
--warning:   #B26A12;
--danger:    #B33A3A;
--focus:     #8A4F12;
```

Dark:

```css
--bg:        #131210;
--surface:   #1B1916;
--surface-2: #24211C;
--surface-3: #2D2923;
--ink:       #ECE7DD;
--muted:     #A8A196;
--line:      #332E27;
--accent:    #E7A94A;
--accent-text:#F0C066;
--accent-soft:#3A2C17;
--success:   #63B98C;
--warning:   #E0A45C;
--danger:    #E08080;
--focus:     #F0C066;
```

### 4.3 Rules

- Never place white cards directly on warm paper. Use `--surface` plus
  `--line`; use `--surface-2` for hover and selected-soft.
- Amber is never used for body text on paper or dark surfaces. Use
  `--accent-text`.
- `--accent` is for one primary action per view, active navigation and focus
  emphasis.
- `--accent-soft` is for hit highlights, citation chips and selection
  backgrounds.
- Semantic colors are reserved for status; do not tint whole pages.
- Borders use tokens, not `rgba(0,0,0,...)` inline.
- Target contrast: body >= 7:1, metadata >= 4.5:1, large display >= 3:1.
- Dark mode is designed independently: elevation gets lighter, not darker.

### 4.4 Contrast targets

- `--ink` on `--bg`: at least 12:1;
- `--muted` on `--bg`: at least 4.5:1;
- `--accent-text` on `--bg` and `--surface`: at least 4.5:1;
- focus ring against adjacent surface: at least 3:1;
- chart/graph series: do not rely on hue alone; add labels or patterns.

## 5. Typography and spacing

System stack only; no web-font download by default:

```css
--font: ui-sans-serif, -apple-system, "Segoe UI Variable", "Segoe UI",
        system-ui, sans-serif;
--mono: ui-monospace, "Cascadia Mono", Consolas, monospace;
```

Scale:

| Token | Size / line | Use |
|---|---|---|
| display | 28 / 36 | page title |
| h1 | 24 / 32 | view heading |
| h2 | 18 / 26 | section |
| body | 15 / 24 | prose |
| body-small | 14 / 22 | controls |
| meta | 13 / 18 | counts, paths |
| micro | 12 / 16 | chips, keyboard hints |
| code | 13 / 20 | code, metadata |

Spacing stays on the 4 px scale. Radii: 8 px controls, 12 px rows, 20 px
overlays. Shadows are almost invisible in light mode and replaced by lighter
surfaces in dark mode.

## 6. Layout

### 6.1 Shell

Target:

```text
┌ rail ─┬────────────── canvas ──────────────┬ inspector ─┐
│ mark  │ breadcrumb / command bar           │ only when  │
│ nav   │ content                            │ selected   │
│ recents                                      │
└───────┴────────────────────────────────────┴────────────┘
```

- Rail: 72 px collapsed, 240 px expanded; icons plus labels.
- Recents and pinned notes at the top of the sidebar.
- Active nav uses a left indicator and `--accent-soft`, not a floating card.
- Theme toggle moves to Settings or the command palette.
- Top bar: mark, breadcrumb/page title, global search/command, sync state.
- The developer status bar is hidden; counts move to a status popover or
  Settings → Health.
- The inspector is closed by default and opens for a selected result, note or
  answer source.

### 6.2 Responsive

- >= 1200 px: rail + canvas + inspector.
- 900–1199 px: rail + canvas; inspector as a right sheet.
- < 900 px: bottom nav, search-first header, capture FAB, inspector as a
  full-height sheet.
- Safe-area insets on iOS and installed PWA.

## 7. Search and Ask

### 7.1 One composer

```text
[ Search or ask…                              ]  Search  Ask  ⌘K
```

- Enter runs search; `Cmd/Ctrl+Enter` runs Ask.
- Mode chips: `Auto`, `Notes`, `Ask`.
- Recent queries and saved searches appear under an empty input.
- No permanent right rail.

### 7.2 Results

- Dense list, not cards.
- One row: title, two-line snippet, source path, one or two chips.
- Rank/debug (`vector #1`, `bm25 #1`, cosine) is hidden behind **Why**.
- Selected row uses `--accent-soft`; hover uses `--surface-2`.
- Actions (open, copy link, ask about this) appear on hover/focus.
- Keyboard: `j`/`k`, `Enter`, `/`, `Escape`.
- Empty state offers example queries, not just "no results".
- The result count is announced with `aria-live="polite"`.

### 7.3 Ask

- Answer streams under the composer.
- Citations are inline chips that open the source in the inspector.
- Sources are not a separate permanent column.
- Follow-up suggestions are optional and dismissible.
- A failed model call keeps the search results and explains what failed.

## 8. Notes, digest and settings

- Note page: max readable width ~720 px, sticky outline on wide screens.
- Editor toolbar: text buttons become icon buttons with labels in tooltips.
- Digest: task/meeting rows use the same dense list language; actions are
  visible on hover/focus.
- Settings: groups become a two-column layout on wide screens; secrets remain
  write-only; destructive actions use `--danger` and a confirmation panel.
- Tables and code use `--surface-2` and `--line`; no pure black background.

## 9. Motion and interaction

- 120–180 ms, `cubic-bezier(.2,.7,.3,1)`.
- No layout animation on page load.
- Skeletons match final row heights.
- `prefers-reduced-motion: reduce` disables transitions and transforms.
- Focus ring: 2 px `--focus`, 2 px offset, never removed.
- Hover is enhancement only; actions must be reachable by keyboard.

## 10. Accessibility

- WCAG 2.2 AA target.
- 4.5:1 text, 3:1 large text and UI boundaries.
- 44 px minimum touch targets on mobile.
- Visible focus for every interactive element.
- One `h1` per view; headings follow order.
- `aria-live` for result counts, saved state and answer streaming.
- Works at 200% zoom without horizontal scrolling.
- Color is never the only signal; pair with text or icon.
- Test with keyboard-only navigation and a screen reader on digest, search and
  settings.

## 11. PWA changes needed

### 11.1 Manifest

`web/vite.config.ts`:

```ts
manifest: {
  id: "/",
  name: "engram",
  short_name: "engram",
  description: "A private knowledge base: markdown in, cited answers out.",
  start_url: "/",
  scope: "/",
  display: "standalone",
  display_override: ["standalone", "minimal-ui"],
  background_color: "#F3EFE6",
  theme_color: "#F3EFE6",
  lang: "en",
  categories: ["productivity", "notes"],
  icons: [192, 512, maskable 512, apple touch],
  screenshots: [
    { src: "/screenshots/search-wide.png", sizes: "1280x800",
      type: "image/png", form_factor: "wide" },
    { src: "/screenshots/search-narrow.png", sizes: "720x1280",
      type: "image/png", form_factor: "narrow" }
  ],
  shortcuts: [
    { name: "Search", url: "/search" },
    { name: "Today", url: "/capture" },
    { name: "Digest", url: "/" }
  ],
  share_target: { /* existing POST /share */ }
}
```

Notes:

- Keep `id` stable so an installed app keeps its identity.
- Add `screenshots` for richer install UI.
- Add `shortcuts`; test they survive installation.
- If adopting a custom title bar, use
  `display_override: ["window-controls-overlay", "standalone"]` and implement
  the titlebar CSS; not required for the first redesign slice.
- Do not use a transparent or low-contrast icon; keep the maskable safe zone.
- Bump a cache/version marker whenever manifest icons or theme colors change.

### 11.2 Title and chrome

- `document.title` is set per route (`routeTitle`).
- Installed window title and page identity must not duplicate the wordmark.
- In `display-mode: standalone` / `minimal-ui`, hide `.brand` text and show
  only `.brand-icon` plus `.brand-page`.
- If `window-controls-overlay` is adopted later:
  - reserve the titlebar area with `env(titlebar-area-*)`;
  - make the drag region explicit;
  - keep window controls visible;
  - provide a fallback for Firefox/Safari;
  - do not hide the system controls.

### 11.3 Theme color and dark mode

- `theme_color` in manifest is static; update
  `<meta name="theme-color">` from JS when the user switches theme.
- Add `<meta name="color-scheme" content="light dark">`.
- Match PWA splash `background_color` to `--bg`.
- Dark theme needs its own `theme_color` and icon contrast check.
- Do not let the OS frame flash light before dark CSS loads.

### 11.4 Service worker and updates

- Versioned cache via Workbox; bump on every asset change.
- New build shows **Reload**, never swaps under an open page.
- Precache: shell, CSS, icons, favicon, manifest, offline fallback.
- Runtime cache: note assets and PDFs only where policy allows.
- Offline note cache and capture queue stay in IndexedDB.
- Ensure `manifest.webmanifest`, icons and screenshots are served with correct
  content types and are not blocked by auth.

### 11.5 Install flow

- Show **Install app** only when `beforeinstallprompt` is available and the app
  is not installed.
- After install, replace with **Installed** or hide.
- If the OS still shows an old icon after a manifest/icon change, document the
  one-time uninstall/reinstall step; OS icon caches are outside the web app.
- The in-app mark and page title update without reinstall.

### 11.6 Safe areas and mobile

- `viewport-fit=cover` already present.
- Use `env(safe-area-inset-*)` on bottom nav, capture FAB and sheets.
- Test installed PWA on Android and iOS home screen.
- Keep the share target working after route/manifest changes.

### 11.7 PWA test matrix

- Chrome/Edge desktop install: icon, name, start URL, title.
- Chrome Android install: maskable icon, splash, share target, offline.
- Safari iOS add-to-home-screen: apple touch icon, standalone title, safe area.
- New build while app is open: **Reload** banner.
- Offline: shell opens, cached note readable, capture queues, reconnect flushes.
- Dark mode: system frame, splash and app surfaces match.
- Lighthouse: installable, no manifest warnings.

## 12. Implementation phases

1. **Tokens and shell** — update tokens, surfaces, type scale, brand/page context.
2. **Search and Ask** — one composer, dense results, Why disclosure, inspector.
3. **Sidebar and status** — rail, recents, hide developer status, theme toggle move.
4. **Notes/digest/settings** — shared row language, icon toolbar, empty/error states.
5. **PWA** — manifest screenshots/shortcuts, theme-color sync, icon cache notes.
6. **Verification** — contrast audit, Lighthouse, e2e titles/install/offline.

Each phase must keep `tests/unit/test_layout.py`, `npm run size`, Vitest,
Playwright and the OpenAPI contract green.

## 13. Acceptance criteria

- Body text contrast >= 7:1; metadata >= 4.5:1.
- No white card on warm paper without a visible boundary.
- Search results fit 2x more rows on the same viewport.
- Search and Ask are reachable from one composer.
- Inspector is closed by default and opens from a selected source.
- Browser tab and installed window title identify the current page.
- Installed app shows the mark and page context, not the wordmark twice.
- Manifest has 192/512/maskable icons, screenshots and shortcuts.
- PWA update shows Reload; offline shell and capture queue still work.
- 45+ Vitest, 20+ Playwright, layout and size budgets pass.
- Lighthouse accessibility, best practices and SEO stay at 1.00.
