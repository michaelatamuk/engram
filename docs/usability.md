# Usability pass (S12.9)

Recorded 2026-12-03 against the built client on `http://127.0.0.1:7850`, with a
real vault of three notes. Each row is a task a new person performs once.

| # | Task | Result |
|---|---|---|
| 1 | Capture the first thought | Pass. Capture button → type → **Capture**; the note opened and was indexed in about 2 seconds (target: under 60). On an empty vault the digest offers onboarding first. |
| 2 | Open a note | Pass. Notes → note; the transition is local and well under 1 second. |
| 3 | Ask a question with the keyboard only | Pass. `/` focuses search, Tab reaches **Ask**, Enter starts it; answers stream and citations are focusable. `Ctrl/Cmd+Shift+N` (or `Alt+N`) opens capture. |
| 4 | Change a setting without help | Pass. Settings opens in Simple mode; Theme, Text size, Results per page and the answer model are plain-language controls with a Save bar. No environment variable or technical name appears in primary copy. |
| 5 | Use it at 390 px | Pass. Sidebar is replaced by a five-item bottom bar with a capture button, the technical name stays behind “What does this mean?”, and all pages are single-column. Verified at 600 px and against the same `max-width: 900px` rules (headless Chrome enforces a wider minimum window; a phone viewport uses the same CSS). |
| 6 | Reach every place without a dead end | Pass. Empty vault → onboarding; empty search, tags, timeline, graph and notes have explicit empty states; offline note falls back to the cached copy; failed model calls show a sentence and the CLI alternative. |
| 7 | Never see an unstyled state | Pass. Each route has a skeleton, empty and error state; the shell is styled before the first API call. |
| 8 | Read a note offline | Pass. Opened a note, stopped the server, navigated away and back: the note rendered from IndexedDB with an **offline copy** badge. |
| 9 | Capture offline and reconnect | Pass. With the server stopped, quick capture stayed in the modal until the network failed, then queued; the header showed **1 waiting**. After the server returned and `online` fired, the queue drained and the inbox note existed. |
| 10 | Edit the same note on two devices | Pass. An offline save was queued; the file changed independently; reconnect produced a **conflict** badge and a panel with **Keep mine**, **Keep theirs**, **Keep both**. “Keep both” created a new note from the offline body and cleared the queue. |

## Fixes made during the pass

- The 390 px header overflowed; the install and capture buttons moved off the
  phone header (capture lives in the bottom bar, install in the menu sheet).
- The bottom bar was hidden by the desktop `display: none` rule; the mobile
  override now wins and the bar is fixed to the viewport.
- An offline save showed stale body text; the reading view now re-renders the
  queued body.
- “Keep both” used to include front matter in the new note; it now saves the
  body only.
- A network copy said “synced” while offline; the badge now says
  **offline copy**.
