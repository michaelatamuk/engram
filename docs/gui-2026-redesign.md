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
- **fast** — skeletons, no layout jumps, small bundles, restrained motion;
- **the reading surface is the product** — prose measure, type size and line
  rhythm are design decisions, not CSS defaults;
- **provenance over personality** — AI output is always anchored to sources;
  no decorative AI chrome and no vague `Auto` mode;
- **every state is designed** — empty, loading, error, offline, partial and
  conflict states;
- **one visible command** — search/command is reachable from every screen
  without a nav trip.

Non-goals: glass everywhere, neon gradients, dark patterns, a custom title bar
on every platform, infinite dashboard cards, consumer-social patterns.

## 2. Already shipped

These changes are on `main` and are already reflected in tests:

- route-aware browser title via `routeTitle()` in `web/src/router.ts`;
- the brand lockup is **hexagon mark + wordmark** once in the rail header; the
  mark is unchanged, the wordmark is lighter (15 px / 600);
- the top bar starts with the global search field; it no longer repeats the
  brand;
- installed PWA and browser use the same lockup, so display mode cannot
  reintroduce a duplicate label;
- favicon, 192/512/maskable icons, apple touch icon and manifest are served by
  the FastAPI static routes;
- Search has a visible `h1`, dense rows, real `<a href>` links, `aria-current`
  and sanitized snippets; bulk/table tools are collapsed behind **Search
  tools** only when needed;
- note title, metadata and actions share the page header; secondary actions
  live behind **More**, not in a row after the content;
- Focus on a note or reader hides the shell and `Esc` restores it;
- answer citations `[1]` are inline buttons that open and highlight the source;
- hovering a wikilink shows a compact title/excerpt preview;
- highlights with comments render inline: the quote is marked and a margin pin
  opens the comment popover;
- Notes filters are property/value selects with removable chips; sort, view,
  columns and saved views share one labelled toolbar; empty state offers
  **Clear filters**;
- the top bar has a global search field on every page, desktop and mobile;
- the sidebar has four primary destinations (Today, Notes, Library, Review)
  and a separated Settings utility slot; Highlights, Tags, Timeline and Graph
  are tabs inside Notes, not rail items;
- Install moved out of the header; Settings already hosts the install action;
- the manifest has a stable `id`, shortcuts, categories and the new palette;
- theme switching updates `<meta name="theme-color">` and `color-scheme` is
  declared in `index.html`;
- icon PNGs keep the existing hexagon mark for the installed/PWA icon and the
  rail lockup;
- `/capture` no longer renders the digest behind the modal;
- the light palette uses brand paper `#F7F5EF`, white cards and white controls;
  the amber is the lighter brand `#E0A33E`, with darker text accents for
  contrast;
- note prose is 16 px / 1.7 with a 72ch cap;
- the digest empty state respects meetings, saved views and serendipity;
- Settings no longer prints an absolute path;
- Ask failures use user-facing copy instead of endpoint/model details;
- Playwright coverage in `web/e2e/titles.spec.ts` and
  `web/e2e/accessibility.spec.ts`;
- unit coverage in `web/src/router.test.ts` and
  `web/src/lib/search-groups.test.ts`.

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

### 2.1 Review-required changes

All review-required GUI changes are now implemented. Remaining ideas are
enhancements, not gaps in this redesign:

- a dedicated mobile density preference;
- richer outline controls and table-of-contents pinning;
- custom themes beyond light/dark.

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
- dark mode is an inversion of the light palette, not a separately tuned one;
- the page name is repeated three times on the Notes screen: installed title
  bar, header context and page `H1` (fixed by making the header icon-only);
- Notes controls have four different button weights on one screen
  (`Apply`, `Save view`, `Saved views…`, `Remove view`, `Download CSV`);
  disabled controls look like active dropdowns;
- note links in the Notes table use underlined body-link styling instead of
  row-level navigation;
- the empty content area is very large because controls take two full rows.

### 3.1 Measured audit (before the first fixes)

These were observed on the running e2e client; the shipped list above records
what has already been corrected.

- Search has no `h1`; axe reports `page-has-heading-one`.
- `/capture` renders the digest and the capture modal together, producing two
  `h1` elements and duplicate landmarks.
- The digest shows “Worth revisiting” next to “Nothing to resurface yet”; the
  empty-state component ignores `serendipity`.
- Settings prints an absolute filesystem path and raw ISO timestamps.
- Note prose is 14 px / 1.65 at 812 px wide on desktop.
- At 1024 px the note column is 396 px while the metadata rail is 320 px;
  content loses to chrome.
- Search result rows are `<button>` elements without `href`; middle-click and
  copy-link do not work. `j`/`k` selection sets no `aria-current`.
- Search snippets leak `[[wikilinks]]`, `![[embeds]]` and `^block-id`.
- Ask errors expose endpoint, model name and provider details.
- The Notes screen has three stacked toolbars; mobile shows about 600 px of
  controls before the first row.
- Dark mode cards are about 1.07:1 from the page; the active nav pill is barely
  visible.
- The header icon is an opaque cream square in dark installed chrome.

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
--line:      #DDD3C3;  /* decorative separators */
--control-border: #A89C8B; /* controls, >= 3:1 */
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
--control-border: #575046;
--accent:    #E7A94A;
--accent-text:#F0C066;
--accent-soft:#3A2C17;
--success:   #63B98C;
--warning:   #E0A45C;
--danger:    #E08080;
--focus:     #F0C066;
```

### 4.3 Rules

- Never place white cards directly on warm paper. Use `--surface` plus a
  visible boundary; use `--surface-2` for hover and selected-soft.
- `--surface-2` must differ from `--bg` by at least ~1.18 luminance ratio, or
  be paired with a border/left bar. A 1.09 delta is not a hover state.
- Amber is never used for body text on paper or dark surfaces. Use
  `--accent-text`.
- `--accent` is for one primary action per view, active navigation and focus
  emphasis.
- Primary buttons use **ink text on amber** (5.35:1), not white on amber
  (3.38:1). If white is required, darken the accent until it passes 4.5:1.
- `--accent-soft` is for hit highlights, citation chips and selection
  backgrounds.
- Controls use `--control-border`, not the decorative `--line`.
- Semantic colors are reserved for status; do not tint whole pages.
- Borders use tokens, not `rgba(0,0,0,...)` inline.
- Dark mode is designed independently: elevation gets lighter, not darker.

### 4.4 Contrast audit

Measured against the proposed light palette:

| Pair | Ratio | Verdict |
|---|---|---|
| `--ink` on `--bg` | ~14.0:1 | pass |
| `--muted` on `--bg` | ~5.1:1 | pass |
| `--accent-text` on `--bg` | ~5.6:1 | pass |
| `--accent` on `--bg` | 2.95:1 | fail for text/focus |
| white on `--accent` | 3.38:1 | fail at body size |
| `--line` on `--bg` | 1.29:1 | decorative only |
| `--surface` / `--surface-2` vs `--bg` | ~1.09:1 | too flat |

Targets:

- body >= 7:1;
- metadata >= 4.5:1;
- large display >= 3:1;
- control borders and focus >= 3:1;
- chart series must not rely on hue alone; add labels or patterns.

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

Separate the **UI scale** from the **prose scale**:

- UI stays 13–15 px with tight controls;
- note prose: 16–17 px, line-height 1.6–1.7, measure 65–75 characters,
  width ~680–720 px, paragraph spacing 0.75–1 em;
- reserve mono for paths, counts, shortcuts and code; do not set dates,
  reading time or “synced” in mono;
- choose a deliberate reading face: local Charter / Iowan Old Style / Georgia
  fallback, or a small subsetted bundled face. Do not leave prose to Segoe UI.

Spacing stays on the 4 px scale. Radii: 8 px controls, 12 px rows, 20 px
overlays. Shadows are almost invisible in light mode; dark elevation uses
lighter surfaces plus border, not just tint.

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
- Four primary destinations and one utility slot — not ten equal links:
  - **Today** (default; the daily briefing)
  - **Notes**
  - **Library**
  - **Review**
  - **Settings** (separated at the bottom)
  Highlights, Tags, Timeline and Graph are views inside Notes, exposed by the
  persistent tab row under the page `H1` (`All notes / Highlights / Tags /
  Timeline / Graph`). Search is not a nav item: the top-bar field is always
  visible.
- Recents and pinned notes live in a labelled section with an empty state.
- Active nav uses a soft amber tint and an accent icon, not a floating card
  with a shadow.
- Theme toggle moves to Settings or the command palette.
- Show the mark and wordmark once, as a lockup in the rail header.
- Top bar: global search field, daily note, capture. Page identity lives in the
  view `H1`; do not render both a top-bar title and an `H1` for the same page.
- The developer status bar is hidden; counts move to a status popover or
  Settings → Health.
- Inspector contract:
  - closed by default on result/citation pages;
  - on a note page it is closed until the user opens “Details”;
  - shows one thing: a result’s Why/source, a citation, or note metadata;
  - toggle button lives in the view header, not in the global nav;
  - `Esc` closes it; focus returns to the toggle; focus is trapped only while
    it is a modal sheet;
  - below 1200 px it becomes a right sheet.

### 6.2 Responsive

- >= 1200 px: rail + canvas + inspector.
- 900–1199 px: rail + canvas; inspector as a right sheet. This is the fix for
  the measured 1024 px failure: note content must never be narrower than the
  metadata rail.
- < 900 px: bottom nav, search-first header, capture FAB, inspector as a
  full-height sheet.
- Safe-area insets on iOS and installed PWA.

## 6a. Page frame: one place for page tools

Every route uses the same vertical structure, so the user always knows where
to look:

```text
[ search field, always visible ] [ Today ] [ Capture ]   top bar, every page
[ H1 + description ] [ primary action ] [ ⋯ menu ]
[ filter / sort / view / scope ] same band on every page
[ content ]
```

Rules:

- The top-bar search field is the only global search input. It stays visible on
  every route, including the results page; `/` focuses it and Enter opens
  results. The results page has no second composer.
- `Ctrl K` opens the command palette for actions and quick open; it is not a
  second search field.
- The page `H1` is the only page title.
- A page has exactly one primary action, top right.
- Secondary actions (export, remove view, delete) live in the `⋯` menu.
- Page-local free text always lives in the same filter row, labelled
  **Filter …**; it never pretends to be global search.
- View, sort, layout and scope controls live in the same filter row, not in
  extra toolbars.
- Empty/error copy appears in the content area with the same actions.

Per-page mapping:

| Page | Primary action | Local filter/tools |
|---|---|---|
| Search | Ask | search input, filters |
| Notes | New note | filter, sort, views/layout |
| Library | Add page | source, tag, date, status |
| Highlights | Review due | filter, group |
| Review | — | — |
| Tags/Timeline/Graph | — | scope when relevant |
| Today | Write weekly review | date scope |
| Settings | Save | search settings |

Mobile: the page header keeps the `H1` and primary action; local filters move
to a **Filter** button that opens a sheet in the same position on every page.

## 7. Search and Ask

### 7.1 One composer

```text
[ Search or ask…                              ]  Search  Ask  ⌘K
```

- Enter runs search; `Cmd/Ctrl+Enter` runs Ask.
- Two modes only: `Search` and `Ask`. No vague `Auto` mode.
- Recent queries and saved searches appear under an empty input.
- No permanent right rail.
- One visible search/command affordance in the shell; `⌘K` is a shortcut, not
  the only way in.

### 7.2 Results

- Dense list, not cards.
- One row: title, two-line snippet, source path, one or two chips.
- Rank/debug (`vector #1`, `bm25 #1`, cosine) is hidden behind **Why**.
- Selected row uses `--accent-soft`; hover uses `--surface-2`.
- Actions (open, copy link, ask about this) appear on hover/focus.
- Rows are real `<a href>` links; middle-click, copy link and open-in-new-tab
  work. `j`/`k` moves `aria-current="true"` and focus, not just a CSS class.
- Snapshot snippets are sanitized: strip `[[ ]]`, `![[ ]]`, `^block-id`, raw
  markdown and debug scores.
- Result-row anatomy:
  - note: title, 2-line snippet, path only when ambiguous, tags;
  - PDF: title, page number, snippet;
  - highlight: quote, source title, page/section;
  - grouped passages: one row per note with an expander for extra passages.
- Back from a note restores query, scroll position and selected row.
- Keyboard: `j`/`k`, `Enter`, `/`, `Escape`.
- Empty state offers example queries, not just "no results".
- The result count is announced with `aria-live="polite"`.
- Ask failures say what failed in user terms, offer Retry, and never print
  endpoint, model, provider or stack.

### 7.3 Ask

- Answer streams under the composer.
- Citations are inline chips that open the source in the inspector.
- Sources are not a separate permanent column.
- Follow-up suggestions are optional and dismissible.
- A failed model call keeps the search results and explains what failed.

## 8. Notes, digest and settings

- Note page: max readable width ~720 px, sticky outline on wide screens.
- Editor toolbar: text buttons become icon buttons with labels in tooltips.
- Today: task/meeting rows use the same dense list language; actions are
  visible on hover/focus.
- Settings: groups become a two-column layout on wide screens; secrets remain
  write-only; destructive actions use `--danger` and a confirmation panel.
- Tables and code use `--surface-2` and `--line`; no pure black background.

## 8a. Library, editor and capture

These are the core loops; they are not secondary screens.

Library and reader:

- prose 16–17 px, 65–75 ch, line-height 1.6–1.7, paragraph rhythm;
- the article aligns to the content grid, not the centre of the window;
  highlights live in a sticky right panel on wide screens and stack below on
  narrow ones;
- focus mode hides nav, sidebar and metadata;
- highlight palette works in light and dark; add a non-color cue (underline,
  icon or label);
- PDF dark handling and page/section labels for citations;
- margin notes/citations stay adjacent to the passage, not in a global rail.

Editor:

- decide edit vs preview vs split; do not make the user guess;
- save states: saved, saving, unsaved, conflict, offline queued;
- conflict panel shows both versions and offers keep mine/theirs;
- command surface for links, properties, citations and block IDs;
- `Esc` does not discard unsaved work; it asks or saves a draft.

Capture:

- `/capture` must render one surface, one `h1`, no digest behind it;
- URL capture turns a page into a readable note with provenance;
- voice capture produces a structured note, not an unlabelled blob;
- save-and-new keeps the flow for multiple captures;
- offline queue state is visible; failed capture is recoverable.

## 8b. Content surfaces

One shared row grammar for note, digest, reading, highlights, review, tags,
timeline, graph and agent memory:

```text
[ leading cue ] [ title ] [ snippet / reason ] [ metadata ] [ actions ]
```

Minimum per surface:

- **Today** - human date (`Today, Thursday 4 December`), titles not paths,
  reason/excerpt, action; a real briefing.
- **Notes** — title, tags, relative modified date, row-level navigation; no
  underlined raw paths.
- **Library** — title, author/source, progress, saved date.
- **Highlights** — quote, source, page/section, review state.
- **Review** — prompt, source, last result, next interval.
- **Tags/Timeline** — counts/dates, no empty decorative dots.
- **Graph** — selected node inspector, not a permanent second canvas.
- **Agent memory/activity** — scope, provenance, proposal state, latency/error
  without note content.

Each surface needs an empty state with a next action, not just “No items”.

## 8c. Empty, loading and error states

- Skeleton height matches the final row; no spinner-only pages.
- Empty search offers 3 example queries and filters.
- Empty digest never appears next to real content (`serendipity` bug).
- Ask errors hide endpoint/model/provider; offer Retry and keep results.
- Offline search says search needs the server; cached notes remain readable.
- No absolute paths, raw ISO timestamps or stack traces in UI.
- Every route has a snapshot for empty, loading, error and populated state.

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

## 11. Icon and brand assets

The icon is part of the color system, not a separate decoration. When the
accent or paper changes, regenerate the icon from source; do not apply a CSS
filter or leave the old amber.

### 11.1 Source and variants

Keep one source asset (SVG preferred) and export:

| Asset | Size | Use |
|---|---|---|
| `favicon.ico` | 16/32/48 | browser tab |
| `favicon-32.png` | 32x32 | modern tab |
| `apple-touch-icon.png` | 180x180 | iOS home screen |
| `icon-192.png` | 192x192 | Android/PWA |
| `icon-512.png` | 512x512 | splash/install |
| `icon-maskable-512.png` | 512x512 | Android maskable |

Rules:

- icon fill uses the new `--accent`; the inner mark uses `--ink` or a
  contrast-safe dark tone;
- the icon must stay readable at 32 px;
- maskable icon keeps the mark inside the central 80% safe zone and has an
  opaque background;
- do not put small text in the icon;
- light and dark themes share one icon unless the browser supports themed
  icons; the icon must work on both light and dark OS backgrounds;
- `docs/brand/mark.svg` is the flat source; the PNG/favicon set is generated
  from it and uses the same accent/ink as the UI. Regenerate all sizes in one
  pass when the palette changes;
- use a **transparent in-app mark** in the header; keep the opaque background
  only for maskable/home-screen icons;
- design a 16/24 px variant with heavier strokes and a smaller inner circle;
- show the mark + wordmark lockup once in the rail header. Mark-only on
  every screen removes the brand anchor.

### 11.2 Regeneration and cache

- Regenerate all sizes from the same source in one pass.
- Update `--accent` and the icon in the same commit.
- Update `theme_color`/`background_color` and manifest cache/version.
- Bump the service-worker cache when icons or manifest change.
- Installed PWA icons are cached by the OS: after an icon change, one
  uninstall/reinstall may be required; document this in the release note.
- Verify `/favicon.ico`, `/favicon-32.png`, `/icons/*.png` and
  `/manifest.webmanifest` return 200 with the right content type.
- Check the icon at 100% and at 32 px on light and dark desktop backgrounds.

## 12. PWA changes needed

### 12.1 Manifest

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
  background_color: "#F3EFE6",
  theme_color: "#F7F5EF",
  lang: "en",
  categories: ["productivity", "notes"],
  icons: [192, 512, maskable 512, apple touch],
  shortcuts: [
    { name: "Search", url: "/search" },
    { name: "Capture", url: "/capture" },
    { name: "Today", url: "/" }
  ],
  share_target: { /* existing POST /share */ }
}
```

Notes:

- Keep `id` stable so an installed app keeps its identity.
- Add `shortcuts`; test they survive installation.
- No custom title bar and no `window-controls-overlay` in this redesign. The
  complexity and fallback cost are not justified for a single-user local app.
- Do not add screenshots: they are maintenance burden, can leak note content,
  and `**/*.png` precache would copy them into the offline shell.
- Do not use a transparent or low-contrast icon for maskable/home-screen; keep
  the safe zone. Use a separate transparent mark for the in-app header.
- No manual cache bump: Workbox revisions are content-hashed. The real rule is
  to avoid putting install-only images under the precache glob.

### 12.2 Title and chrome

- `document.title` is set per route (`routeTitle`).
- Installed window title and page identity must not duplicate the wordmark.
- The header brand is icon-only in every display mode. The page name is shown
  once, in the page `H1`; the OS title bar/tab shows the route title.
- If `window-controls-overlay` is adopted later:
  - reserve the titlebar area with `env(titlebar-area-*)`;
  - make the drag region explicit;
  - keep window controls visible;
  - provide a fallback for Firefox/Safari;
  - do not hide the system controls.

### 12.3 Theme color and dark mode

- `theme_color` in the manifest is static and cannot vary per theme. Only
  `<meta name="theme-color">` can update after load.
- Add `<meta name="color-scheme" content="light dark">`.
- Match PWA splash `background_color` to `--bg`.
- Add a blocking inline theme bootstrap in `index.html` so `data-theme` is set
  before first paint; otherwise dark mode flashes a light frame.
- Verify the header mark has enough contrast on dark chrome; an opaque cream
  square looks like a sticker.

### 12.4 Service worker and updates

- Versioned cache via Workbox; bump on every asset change.
- New build shows **Reload**, never swaps under an open page.
- Precache: shell, CSS, icons, favicon, manifest, offline fallback.
- Runtime cache: note assets and PDFs only where policy allows.
- Offline note cache and capture queue stay in IndexedDB.
- Offline search is unavailable by design; the UI must say so and offer cached
  notes, not a generic network error.
- Ensure `manifest.webmanifest` and icons are served with correct content types
  and are not blocked by auth.

### 12.5 Install flow

- Show **Install app** only when `beforeinstallprompt` is available and the app
  is not installed. Move it to Settings, not the header.
- After install, replace with **Installed** or hide.
- iOS has no `beforeinstallprompt`; show short “Share → Add to Home Screen”
  instructions instead.
- If the OS still shows an old icon after a manifest/icon change, document the
  one-time uninstall/reinstall step; OS icon caches are outside the web app.
- The in-app mark and page title update without reinstall.

### 12.6 Safe areas and mobile

- `viewport-fit=cover` already present.
- Use `env(safe-area-inset-*)` on bottom nav, capture FAB and sheets.
- Test installed PWA on Android and iOS home screen.
- Keep the share target working after route/manifest changes.

### 12.7 PWA test matrix

- Chrome/Edge desktop install: icon, name, start URL, title.
- Chrome Android install: maskable icon, splash, share target, offline.
- Safari iOS add-to-home-screen: apple touch icon, standalone title, safe area.
- New build while app is open: **Reload** banner.
- Offline: shell opens, cached note readable, capture queues, reconnect flushes.
- Offline search: UI explicitly says search is unavailable.
- Dark mode: theme bootstrap prevents a light flash; system frame and surfaces
  match.
- Chrome DevTools → Application: manifest, service worker, icons and cache are
  valid; no manual “Lighthouse installable” audit (removed in Lighthouse 12).

## 13. Implementation phases

1. **Trust and reading** — fix `/capture` double render, digest contradiction,
   settings path leak, Ask error copy, result links/ARIA; set 16–17 px prose at
   65–75 ch; axe clean on every route.
2. **Shell and IA** — global search/command, 5–6 top-level groups, recents,
   page title in one place, inspector contract.
3. **Tokens and contrast** — corrected palette, control borders, hover/selected
   states, dark elevation.
4. **Secondary surfaces** — digest/notes/reading/highlights/review rows, empty
   and error states, settings index/search.
5. **PWA** — `id`, shortcuts, color-scheme, theme-color sync, offline copy,
   iOS install, transparent in-app mark.
6. **Verification** — axe at 390/768/1024/1440 in both themes, visual
   regression, state restoration, keyboard tests.

Each phase must keep `tests/unit/test_layout.py`, `npm run size`, Vitest,
Playwright and the OpenAPI contract green.

## 14. Acceptance criteria

- Body text contrast >= 7:1; metadata >= 4.5:1; controls and focus >= 3:1.
- No white card on warm paper without a visible boundary.
- Primary buttons use ink on amber or a darker accent that passes 4.5:1.
- 10 results visible above the fold at 1440×900; row height <= 72 px; no raw
  markdown, scores or `vector #` in the default row.
- Every result is an `<a href>`; `j`/`k` updates `aria-current` and focus; back
  restores query, scroll and selection.
- Zero axe violations on every route, including `/capture`, at 390/768/1024/1440
  in both themes.
- Note prose >= 16 px, 65–75 ch, no horizontal scroll at 200% zoom.
- No absolute paths, provider URLs, model names or stack traces in UI copy.
- Digest never shows an empty state alongside content; no raw paths where a
  title exists.
- Manifest `id` is stable; theme-color equals the computed theme after toggle;
  offline search says it is unavailable.
- Error/empty/loading copy snapshot tests exist for every route.
- PWA update shows Reload; offline shell and capture queue still work.
- Layout, size and OpenAPI contract tests pass.
