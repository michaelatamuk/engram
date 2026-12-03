# Privacy and egress

engram is local-first. The vault is plain markdown on your disk; the search
index is derived and disposable.

## What leaves the machine

Only when you use a feature that needs it:

| Feature | Destination | Data |
|---|---|---|
| `engram ask`, chat answers, rewrite, rerank | `ENGRAM_LLM_BASE_URL` | the question, retrieved passages, prompt instructions |
| URL capture | the URL you gave | an ordinary `GET` with `engram` as the user agent; private, loopback and metadata addresses are refused on every redirect |
| Telegram capture | `api.telegram.org` | the messages you send the bot and its replies |
| Voice capture | `ENGRAM_LLM_BASE_URL` `/audio/transcriptions` | the recording |
| Embedding (`ENGRAM_EMBED=api`) | `ENGRAM_EMBED_BASE_URL` | note text and queries |
| Settings → Test connection | the configured model endpoint | a `/models` request; the key is sent in the Authorization header |

With `ENGRAM_EMBED=local`, note text never leaves the machine for indexing.
With `ENGRAM_EMBED=hash`, nothing leaves and no model is called.

The browser never sends notes anywhere except the engram server it came from.
The service worker precaches the shell, not note bodies; offline note copies
stay in the browser's IndexedDB. The reading view has no scripts, no remote
images and no third-party requests: saved pages are stored as text.

## What is logged

- The vault and `settings.toml`.
- The SQLite index: note text chunks, links, entities, events and query logs.
- `model_calls`: timestamp, model, purpose, prompt **hash**, token counts and
  latency. It never stores the prompt or note text.
- Server console: startup lines and warnings. Request logging is off.

Secrets are written to `settings.toml` with owner-only permissions where the
OS supports it, are masked in the API, and never appear in the audit log.

## What is never sent

- The whole vault, unless you export it yourself.
- Your search history, unless it is part of a question you ask.
- A secret in a URL, response or log.

Removing the index (`engram reset`) does not touch the vault. Removing the
vault removes the knowledge; back it up first with `engram backup`.
