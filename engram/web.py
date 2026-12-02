"""Minimal local web UI: `engram serve`.

Stdlib only — no FastAPI, no build step, one file. Bound to 127.0.0.1.
"""

from __future__ import annotations

import base64
import hmac
import json
import os
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import ask as ask_mod
from . import config, db
from .search import search as run_search

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>engram</title>
<style>
  :root{ --ink:#1A1A1A; --paper:#F7F5EF; --card:#FFFFFF; --amber:#E0A33E; --muted:#8b8579; }
  *{ box-sizing:border-box; }
  body{ margin:0; background:var(--paper); color:var(--ink); min-height:100vh;
        display:flex; flex-direction:column;
        font:15px/1.55 "Segoe UI",system-ui,-apple-system,sans-serif; }
  header{ display:flex; align-items:center; justify-content:space-between;
          padding:22px 32px; border-bottom:1px solid rgba(0,0,0,.08); }
  .brand{ display:flex; align-items:center; gap:10px; font-weight:600; letter-spacing:-.01em; }
  .brand svg{ width:26px; height:26px; }
  .status{ font:12px ui-monospace,Consolas,monospace; color:var(--muted); }
  main{ max-width:820px; margin:0 auto; padding:40px 24px 80px; flex:1; width:100%; }
  form{ display:flex; gap:10px; }
  input{ flex:1; padding:15px 18px; font:inherit; color:var(--ink);
         background:var(--card); border:1px solid rgba(0,0,0,.14); border-radius:12px;
         outline:none; }
  input:focus{ border-color:var(--amber); box-shadow:0 0 0 3px rgba(224,163,62,.16); }
  button{ padding:15px 20px; font:inherit; font-weight:600; cursor:pointer;
          background:var(--ink); color:var(--paper); border:0; border-radius:12px; }
  button.ghost{ background:transparent; color:var(--ink); border:1px solid rgba(0,0,0,.16); }
  button:disabled{ opacity:.5; cursor:default; }
  .hint{ margin-top:14px; font-size:13px; color:var(--muted); }
  article{ background:var(--card); border:1px solid rgba(0,0,0,.09); border-radius:14px;
           padding:18px 20px; margin-top:14px; }
  article .top{ display:flex; justify-content:space-between; gap:16px; align-items:baseline; }
  .path{ font:12px ui-monospace,Consolas,monospace; color:var(--muted); }
  .score{ font:12px ui-monospace,Consolas,monospace; color:var(--amber); white-space:nowrap; }
  h2{ font-size:15px; margin:6px 0 8px; font-weight:600; }
  p.snip{ margin:0; color:#3d3a35; }
  .full{ margin-top:12px; padding-top:12px; border-top:1px dashed rgba(0,0,0,.12);
         font:13px/1.6 ui-monospace,Consolas,monospace; white-space:pre-wrap; color:#4a463f; }
  .answer{ background:#FFFDF7; border:1px solid rgba(224,163,62,.5); border-radius:14px;
           padding:20px 22px; margin-top:18px; white-space:pre-wrap; }
  .answer .srcs{ margin-top:14px; padding-top:12px; border-top:1px dashed rgba(0,0,0,.12);
                 font:12px ui-monospace,Consolas,monospace; color:var(--muted); white-space:normal; }
  .err{ background:#FDF1EF; border-color:rgba(200,70,50,.35); }
  footer{ padding:10px 32px; font:12px ui-monospace,Consolas,monospace; color:var(--muted);
          border-top:1px solid rgba(0,0,0,.08); }
  .hidden{ display:none; }
</style>
</head>
<body>
<header>
  <div class="brand">
    <svg viewBox="0 0 512 512" aria-hidden="true">
      <path d="M256 88 L394 168 L394 344 L256 424 L118 344 L118 168 Z"
            fill="#F7F5EF" stroke="#1A1A1A" stroke-width="26" stroke-linejoin="round"/>
      <path d="M256 172 L334 217 L334 312 L256 357 L178 312 L178 217 Z" fill="#E0A33E"/>
    </svg>
    <span>engram</span>
  </div>
  <div class="status" id="status">loading…</div>
</header>

<main>
  <form id="search">
    <input id="q" placeholder="Search your vault…" autocomplete="off" autofocus>
    <button type="submit" id="searchBtn">Search</button>
    <button type="button" class="ghost" id="askBtn" title="Answer with the model">Ask</button>
  </form>
  <div class="hint" id="hint">Enter to search. Ask sends the question to the model with the retrieved snippets.</div>

  <section id="answer" class="answer hidden"></section>
  <section id="results"></section>
</main>

<footer id="foot"></footer>

<script>
const $ = (id) => document.getElementById(id);
const esc = (s) => (s || "").replace(/[&<>]/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]));

function showAnswer(html, isError) {
  const box = $("answer");
  box.className = "answer" + (isError ? " err" : "");
  box.innerHTML = html;
  box.classList.remove("hidden");
}

async function loadStats() {
  try {
    const r = await fetch("/api/stats");
    const s = await r.json();
    $("status").textContent = `${s.files} files · ${s.chunks} chunks · ${s.embedder}`;
    $("foot").textContent = `vault: ${s.vault}`;
  } catch (e) {
    $("status").textContent = "index unavailable";
  }
}

async function runSearch(q) {
  $("results").innerHTML = "";
  $("answer").classList.add("hidden");
  const r = await fetch("/api/search?q=" + encodeURIComponent(q));
  const data = await r.json();
  if (data.error) {
    $("results").innerHTML = `<article><p class="snip">${esc(data.error)}</p></article>`;
    return;
  }
  if (!data.items.length) {
    $("results").innerHTML = `<article><p class="snip">Nothing found.</p></article>`;
    return;
  }
  $("results").innerHTML = data.items.map((hit, i) => `
    <article data-i="${i}">
      <div class="top">
        <span class="path">${esc(hit.path)}</span>
        <span class="score" title="${hit.cosine > 0 ? "vector cosine" : "matched by keywords only"}">${hit.cosine > 0 ? hit.cosine.toFixed(3) : "bm25"}</span>
      </div>
      <h2>${esc(hit.heading) || "—"}</h2>
      <p class="snip">${esc(hit.snippet)}</p>
      <div class="full hidden">${esc(hit.text)}</div>
    </article>`).join("");
  document.querySelectorAll("article").forEach((el) => {
    el.addEventListener("click", () => el.querySelector(".full").classList.toggle("hidden"));
  });
}

async function runAsk(q) {
  $("askBtn").disabled = true;
  showAnswer("<em>thinking…</em>", false);
  try {
    const r = await fetch("/api/ask", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({q})
    });
    const data = await r.json();
    if (data.error) {
      showAnswer(esc(data.error), true);
      return;
    }
    const sources = (data.sources || [])
      .map((s) => `[${s.n}] ${esc(s.path)} › ${esc(s.heading)}`).join("<br>");
    showAnswer(`${esc(data.answer)}<div class="srcs">${sources}</div>`, false);
  } finally {
    $("askBtn").disabled = false;
  }
}

$("search").addEventListener("submit", (e) => {
  e.preventDefault();
  const q = $("q").value.trim();
  if (q) runSearch(q);
});
$("askBtn").addEventListener("click", () => {
  const q = $("q").value.trim();
  if (q) runAsk(q);
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") { $("q").value = ""; $("results").innerHTML = ""; $("answer").classList.add("hidden"); }
});
loadStats();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    server_version = "engram"

    def log_message(self, fmt, *args):  # keep the console quiet
        pass

    def _authorized(self) -> bool:
        """HTTP Basic auth, enabled only when ENGRAM_TOKEN is set.

        Username is ignored, password is the token. Browsers handle the
        prompt themselves, so the page needs no auth code.
        """
        token = os.getenv("ENGRAM_TOKEN", "")
        if not token:
            return True

        header = self.headers.get("Authorization", "")
        if not header.startswith("Basic "):
            return False

        try:
            decoded = base64.b64decode(header[6:]).decode("utf-8")
        except Exception:
            return False

        _, _, password = decoded.partition(":")
        return hmac.compare_digest(password, token)

    def _unauthorized(self) -> None:
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="engram", charset="UTF-8"')
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _send(self, status: int, body: str | bytes, ctype: str) -> None:
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, payload, status: int = 200) -> None:
        self._send(status, json.dumps(payload, ensure_ascii=False),
                   "application/json; charset=utf-8")

    def do_GET(self):  # noqa: N802
        if not self._authorized():
            return self._unauthorized()
        route = urlparse(self.path)

        if route.path in ("/", "/index.html"):
            return self._send(200, PAGE, "text/html; charset=utf-8")
        if route.path == "/favicon.ico":
            return self._send(204, b"", "image/x-icon")

        if route.path == "/api/stats":
            cfg = config.load()
            data = db.stats(db.connect())
            data.update({
                "embedder": f"{cfg.embed_backend}:{cfg.embed_model}",
                "vault": str(cfg.vault),
            })
            return self._json(data)

        if route.path == "/api/search":
            query = (parse_qs(route.query).get("q") or [""])[0].strip()
            if not query:
                return self._json({"items": []})
            try:
                hits = run_search(db.connect(), query, k=8)
            except Exception as exc:
                return self._json({"error": f"{type(exc).__name__}: {exc}", "items": []})
            for hit in hits:
                hit["text"] = hit["text"][:2000]
            return self._json({"items": hits})

        return self._json({"error": "not found"}, 404)

    def do_POST(self):  # noqa: N802
        if not self._authorized():
            return self._unauthorized()
        route = urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self._json({"error": "bad json"}, 400)

        if route.path == "/api/ask":
            question = (body.get("q") or "").strip()
            if not question:
                return self._json({"error": "empty question"})
            try:
                return self._json(ask_mod.ask(db.connect(), question, k=6))
            except SystemExit as exc:
                return self._json({"error": str(exc)})
            except Exception as exc:
                return self._json({"error": f"{type(exc).__name__}: {exc}"})

        return self._json({"error": "not found"}, 404)


def _bind(host: str, port: int) -> ThreadingHTTPServer:
    """Bind the requested address, or any free port if it is taken."""
    try:
        return ThreadingHTTPServer((host, port), Handler)
    except OSError:
        if port == 0:
            raise
        print(f"port {port} is busy, taking a free one")
        return ThreadingHTTPServer((host, 0), Handler)


def serve(host: str = "127.0.0.1", port: int = 7843, open_browser: bool = False) -> None:
    cfg = config.load()
    server = _bind(host, port)
    actual = server.server_address[1]
    shown = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    url = f"http://{shown}:{actual}/"
    auth = "on" if os.getenv("ENGRAM_TOKEN") else "off"
    print(f"engram ui  {url}")
    print(f"bind       {host}:{actual}   auth: {auth}")
    print(f"vault      {cfg.vault}")
    print("ctrl+c to stop")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        server.server_close()
