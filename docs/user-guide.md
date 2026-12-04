# User guide

## Install

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install engram
engram doctor
```

`engram doctor` checks the vault, the index, the configured model and the
endpoint before you rely on them. A first run creates `vault/` (or uses
`ENGRAM_HOME`) with a starter note.

## Capture

- `engram add "a thought" --tag ops`
- The browser: **Capture** (or `Ctrl/Cmd+Shift+N`, `Alt+N`) for text, tags, a
  URL and voice; drop files anywhere; `POST /share` accepts the phone share
  sheet.
- Telegram: set a bot token in Settings → Privacy, then `engram telegram`.
- Email: set the IMAP server, user, app password and folder in
  **Settings → Email**, then run `engram email` or press **Pull email now**.
  The newest messages land in `inbox/email/`; `Message-ID` deduplication makes
  repeated pulls safe. Calendar invites (`.ics`) also create a note under
  `inbox/meetings/` with start/end, organizer, attendees, location and action
  items from the invite description. Attachments (PDF, images, audio, zip) are
  saved under `attachments/` and linked from the email note. Invite updates keep
  the same note by `UID` and `SEQUENCE`; a `STATUS:CANCELLED` invite marks it
  cancelled, and `RRULE` is stored with the meeting. Set **Check email every
  (minutes)** to let `engram serve` pull in the background; the panel shows the
  last pull and the last error.

Captures land in `inbox/`. `engram triage` lists untagged inbox notes.
**Settings → Import and restore** takes Evernote `.enex`, Readwise CSV/JSON,
Roam JSON, Apple Notes/HTML (a file or zip) and a markdown tree; `engram
import PATH` also accepts an Apple Notes/HTML folder.

## Tasks and reminders

Open tasks are markdown checkboxes. Add an optional due date:
`- [ ] send the report @due(2026-12-05)`. Add `@repeat(day)`, `@repeat(week)`
or `@repeat(month)` to a task that comes back. The digest lists open tasks by
due date; overdue items stay visible until checked. **Done** ticks a one-off
task off; a repeating task stays open and moves to its next due date. **Settings → Calendar** downloads
an iCalendar feed of due tasks and annual memory reminders; the same feed is at
`/api/calendar.ics`. Calendar apps usually cannot send Basic auth, so use
**Create feed link** there and subscribe to the private URL it shows. The token
is printed once, can be rotated, and can be revoked without changing the main
password. Confirmed meetings from email invites appear in the same feed with
their start/end, location and `RRULE`; cancelled meetings are omitted.
**Settings → Reminders → Meeting reminder (minutes)** adds an ICS `VALARM`
(default 10 minutes; `0` disables it).

For a daily notification, run `engram notify` from cron/Task Scheduler, or
`engram notify --send` with `ENGRAM_TELEGRAM_TOKEN` and
`ENGRAM_TELEGRAM_CHAT` set. It prints overdue tasks, today's tasks, meetings in
the next three days and reminders within seven days.

`engram serve` can send that message itself. Turn on **Settings → Reminders →
Daily reminders**, choose the time and the Telegram chat, and set the bot token
under **Privacy**. The loop sends at most once per day, skips days with nothing
due, and survives restarts. The same switches are `ENGRAM_NOTIFY`,
`ENGRAM_NOTIFY_TIME` and `ENGRAM_TELEGRAM_CHAT`.

## Digest

The digest shows changed notes, open tasks, **upcoming meetings** from the next
seven days, reminders, projects, reviews due and vault-health hints. Confirmed
meetings link back to their note and show the location.

## Weekly review

**Weekly review** on the digest writes `reviews/week-YYYY-Www.md` (or run
`engram weekly`). The note collects this week's notes, open tasks, stale
personal facts, due reviews and vault-health counts in one markdown file.
Turn on **Notes and indexing → Weekly review note** to write it automatically
every Monday after the digest time while `engram serve` is running.

## Search and ask

- `engram find "why we dropped Kafka"` needs no model.
- `engram ask "what did I decide about storage?"` uses the answer model and
  cites numbered sources. The web search has instant results and an **Ask**
  button.
- `tag:`, `path:`, `after:` and `before:` narrow the query; typed properties
  narrow the **Notes** page (`status=active`).

## Reading and review

Open **Reading** to save a URL. The text is extracted once into `reading/`
with its source, author and status; the reader keeps progress, supports `j`/`k`
and a 65-character measure, and works offline for saved items. Select text and
press `h` (or use the keyboard) to highlight with an optional comment. A
highlight survives edits by re-anchoring, becomes searchable, exports as a
quote and can become a linked note. PDFs use their text layer and page numbers.
Due highlights appear in **Review** (`1` remembered, `2` forgot, `3` later) and
in the digest, capped at 20 a day. `engram readwise export.csv` imports an
existing library.

## Edit and organise

The note view renders markdown, offers a table of contents, backlinks, tags,
typed properties, highlights, revisions, rename, delete-to-trash and "Open in
Obsidian" when the vault is an Obsidian vault. The editor saves with a version
check: if the file changed underneath you, engram shows **Keep mine** /
**Keep theirs** rather than overwriting.

Wikilinks are live: `[[note]]`, `[[note#Heading]]`, `[[note#^block]]` and
`![[note]]` navigate or embed the target; a paragraph ending in `^block-id`
gets a stable anchor. Notes also have table, board and calendar layouts over
typed properties, saved views that survive a reload, and a daily note from a
template.

`engram propose` (or **Generate proposals** in Settings) suggests merges,
entity links and links between similar notes. Accepting a link appends a
wikilink; nothing is applied automatically. Link proposals are capped at 20 per
day, and a rejected pair is remembered.

## Share a note

**Share** in the note toolbar creates a read-only public link and copies it.
The link needs no password and renders the note as a standalone HTML page with
a restrictive CSP, so note content cannot run scripts. Creating a new link for
the same note replaces the old one; **Settings → Shared links** lists active
links and revokes them.

## Personal memory

```bash
engram remember "My birthday is July 30." --on 07-30
engram remember "Temporary fact" --expires 2027-01-01
engram remember "Deploy behind the tunnel" --scope project:engram
engram recall "birthday"
engram recall --scope project:engram
engram why my-birthday-is-july-30
engram forget my-birthday-is-july-30 --reason "wrong date"
engram remember "My birthday is July 31." --key my-birthday-is-july-30 --revive
```

`remember` writes a markdown note under `memory/` with a stable key; `recall`
searches only that folder; `why` shows the note path and revisions; `forget`
moves it to `.engram-trash` and leaves a tombstone with the reason. A tombstone
blocks accidental recreation until `--revive`. `--on MM-DD` adds an annual reminder; the digest
shows it within seven days. `--expires YYYY-MM-DD` hides the fact from `recall`
and the digest after that date, while `why` keeps the provenance. Updating a
fact keeps `created`, adds `valid_from` and a `supersedes` SHA, so `why` shows
the chain. `--scope` is `user`, `project:<id>` or `session:<id>`; recall can
filter by it. The same controls live in **Settings → Memory → Personal facts**.

Every fact also carries `confirmed`, `confirmations` and a `strength` that
halves every 180 days. **Review stale** lists facts untouched for a year;
**Confirm** resets the clock and increments the count, so old facts become
visible before they are trusted blindly. `engram recall --stale` lists them and
`engram confirm KEY` resets the clock from the CLI.

**Edit** fills the form with the full fact and updates the same key. **Export
facts** downloads a JSON backup of every fact (full text, scope, reminder,
expiry, confirmation); **Import facts** upserts from that file and reports
failures per key.

**Find duplicates** compares facts in the same scope and shows similar pairs.
Merging keeps one fact and moves the other to the trash with
`merged into <key>` as the reason, so the decision stays auditable.

## Settings

Settings opens in **Simple** mode with ten everyday choices. **Advanced** adds
search, model, indexing and server settings with an impact sentence before a
change that re-analyses passages. Secrets are write-only. `engram config` does
the same from a terminal. `settings.toml` lives in `ENGRAM_HOME`.

## Git sync

If the vault is a git repository, **Settings → Git sync** shows the branch,
remote, changed files and ahead/behind counts. It can **Commit**, **Pull**,
**Push** and **Sync now** (commit, fast-forward pull, push). Pull uses
`--ff-only`, so a diverged branch stops with an error instead of creating a
merge commit.

```bash
engram git status
engram git commit --message "daily notes"
engram git pull
engram git push
engram git sync
```

## Backup and export

```bash
engram backup ~/engram-backup.zip          # vault + SHA-256 manifest
engram backup ~/engram-backup.zip --with-index
ENGRAM_BACKUP_PASSWORD=... engram backup ~/engram-backup.enc --encrypt
ENGRAM_BACKUP_PASSWORD=... engram restore ~/engram-backup.enc
engram restore ~/engram-backup.zip         # refuses a non-empty vault
engram export --vault ~/engram-vault.zip
engram export --site ~/engram-site.zip
engram export --note notes/atlas.md --html
engram export --digest
```

Encrypted backups use scrypt and AES-GCM; the password is never stored.
`ENGRAM_BACKUP_PASSWORD` works for cron, and the CLI prompts when run
interactively. **Files and maintenance → Encrypted backup** downloads the same
format. Restoring detects encryption automatically; enter the password in
**Import and restore**.

The Settings page exports the vault, a note, the digest or a **read-only HTML
site** as a download. The site zip has an index and one page per note; wikilinks
are rewritten to the exported pages, missing targets become plain text,
duplicate note names get distinct pages, and `attachments/` is copied with the
site so attachment links keep working. `--html` renders headings, lists, code,
tables and wikilinks; raw HTML in the note is escaped. `restore` verifies every checksum before writing and rebuilds
the index.

## Offline and phone

On HTTPS or localhost the client installs as an app. The shell loads offline;
the last opened notes are readable. Captures and edits wait locally and flush
on reconnect. A conflict is visible and never silently overwritten. Search and
answers still need the server.

## Running it

`engram serve` listens on `127.0.0.1:7843`. Put TLS in front (Cloudflare
Tunnel, Caddy, nginx) and set `ENGRAM_ALLOWED_HOSTS` to the public hostname.
The process speaks plain HTTP; do not expose it directly to the internet.
