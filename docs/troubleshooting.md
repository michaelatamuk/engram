# Troubleshooting

Only failures reproduced on the supported path are listed.

## `engram doctor` says the index was built with another model

The embedding model or its dimensions changed. Either run
`engram ingest --reset`, or set the old model back. Search refuses to compare
vectors from two models; it never silently mixes them.

## The answer is "The knowledge base has no information about this."

There may be no matching passage. Check `engram find "the words you expect"`
first. If the words are there but the answer refuses, the model endpoint is
probably down; `engram doctor` and Settings → Health show it.

## `LLM call failed against …`

The endpoint is not answering, the model name is wrong, or the key is missing.
Set **Answer service address**, **Answer model** and **Answer service key** in
Settings (or `ENGRAM_LLM_BASE_URL`, `ENGRAM_LLM_MODEL`, `ENGRAM_LLM_API_KEY`).
`engram find` keeps working without any of them.

## The browser asks for a password I do not know

Use the value of `ENGRAM_TOKEN` (or **Password for the web app**). If it was
changed, restart engram; the setting is marked restart-only.

## "Host not allowed"

The server only answers `localhost`, `127.0.0.1` and `[::1]` by default. Behind
a tunnel or proxy add the public hostname to **Allowed web addresses**
(`ENGRAM_ALLOWED_HOSTS`). This is what stops DNS-rebinding requests.

## "Cross-origin request refused" or 403 from the API

A POST came from another origin, or the browser did not send the CSRF token.
Reload the page so the client fetches `/api/csrf`; do not post from another
site. Command-line clients without an `Origin` header are unaffected.

## 429, "too many requests"

One address spent its model-call budget for the minute. Wait 60 seconds. Raise
**Requests per minute** or **Model calls per question** in Settings → Advanced
if this is normal for you.

## Port already in use

`engram serve` tries a free port and prints it. Pass `--port 0` to always pick
one.

## Upload rejected

Notes are capped at 10 MB, attachments at 25 MB, and attachments must be PNG,
JPEG, GIF, WebP, PDF, audio, WebM, OGG or ZIP. SVG and HTML are refused on
purpose. Rename or convert the file.

## Offline note says "conflict"

Two devices changed the same note. The panel offers **Keep mine**, **Keep
theirs** and **Keep both**; nothing is overwritten until you choose. If the
browser was closed before syncing, reopen the app online; the queue is in
IndexedDB and flushes automatically.

## The app is not offered for install

It must be served over HTTPS or localhost. Open it in Chrome/Edge/Android
Chrome once; the install prompt appears in the header or in the mobile menu.
iOS uses Safari's Share → Add to Home Screen.
