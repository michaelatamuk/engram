# Agents and MCP

engram exposes the vault over the Model Context Protocol. There are two
transports:

| Transport | Start | Writes |
|---|---|---|
| stdio, local | `engram mcp` | `write_note` is available |
| streamable HTTP, remote | `ENGRAM_MCP_TOKEN=... engram mcp --http --port 7867` | read-only plus `propose_note` |

Install the optional SDK with `pip install -e ".[mcp]"`. Both MCP 1.x
(`FastMCP`) and 2.x (`MCPServer`) are supported.

## HTTP connection

```bash
export ENGRAM_MCP_TOKEN="$(openssl rand -hex 32)"
export ENGRAM_ALLOWED_HOSTS="127.0.0.1,agents.example.com"
engram mcp --http --host 127.0.0.1 --port 7867
```

The endpoint is `http://127.0.0.1:7867/mcp`. Send the token as
`Authorization: Bearer <token>` or `X-Engram-Token`.

Do not expose the process directly. Put TLS at a tunnel or reverse proxy, set
`ENGRAM_ALLOWED_HOSTS` to the public hostname, and keep one worker. If a trusted
proxy sets `X-Forwarded-For`, set `ENGRAM_TRUST_PROXY=1` so rate limits key on
the client.

Example remote client config:

```json
{
  "mcpServers": {
    "engram": {
      "url": "https://agents.example.com/mcp",
      "headers": { "Authorization": "Bearer <token>" }
    }
  }
}
```

Local stdio config:

```json
{
  "mcpServers": {
    "engram": {
      "command": "engram",
      "args": ["mcp"]
    }
  }
}
```

## Tokens and scopes

Create one token per agent; only its SHA-256 hash is stored:

```bash
engram mcp token create --name laptop \
  --scopes read,propose --fact-scopes user,project:engram
engram mcp token list
engram mcp token revoke --name laptop
```

`--fact-scopes` limits which personal facts the token can read or propose:
`user`, `project:<id>`, `session:<id>`, or `*` for all. A token without a
matching fact scope cannot recall, remember or forget those facts.

The same controls live in **Settings → Agent tokens**: create, copy the raw
token once, see scopes and last use, and revoke.

- `read` — search, ask, read and recall;
- `propose` — additionally `propose_note` and `remember_memory`;
- direct `write_note` is never exposed over HTTP.

`ENGRAM_MCP_TOKEN` remains a shared fallback token with the server's
`ENGRAM_MCP_SCOPES` (default `read,propose`). `ENGRAM_MCP_SCOPES` is also a
global cap: a per-agent token never gets more than that set. The raw token is
printed once; the database stores only the hash and `last_used`.

## Read-only by default

The HTTP server exposes:

- `search_notes(query, k)` — hybrid search;
- `ask_notes(question)` — cited answer;
- `read_note(path)` — one note;
- `propose_note(path, content, reason)` — queue a write for approval;
- `recall_memory(query, limit)` — read personal facts;
- `remember_memory(text, key, subject, remind, expires, scope)` — local write,
  or a memory proposal over HTTP;
- `propose_forget_memory(key, reason)` — queue forgetting a fact;
- `platform_contract()` — versioned contract and current mode.

It does **not** expose `write_note`. A remote agent cannot modify the vault
directly.

Default scopes are `read,propose`. Set `ENGRAM_MCP_SCOPES=read` to remove the
proposal tools; a read-only agent then has search, ask, read and recall only.
The `platform_contract()` response lists the active scopes.

## Write approval

`propose_note` writes a pending `write` proposal, never a file. Over HTTP,
`remember_memory` writes a pending `memory` proposal and
`propose_forget_memory` writes a `memory_forget` proposal. A human accepts or
rejects them in **Settings → Proposals**. Accepting writes through the same
atomic path as the editor; rejecting remembers the proposal signature.

This is the approval boundary for the agent platform. Read access is immediate;
write access is a human decision.

## Audit and limits

Every tool call writes an `events` row with kind `mcp.tool` and
`{transport, agent, ok, duration_ms, error}`. It never stores note text or
prompt text. **Settings → Agent activity** lists the latest calls with their
agent/token, transport, status and duration. `GET /api/agents/summary`
aggregates totals, today's calls, errors, p50/p95 latency and the busiest
tools/agents without reading note content.

The HTTP transport allows 120 calls per minute per client by default; change it
with `ENGRAM_MCP_RATE_LIMIT`. Each agent also has a daily budget
(`ENGRAM_MCP_DAILY_CALLS`, default 500); Agent tokens shows calls used today.
The stdio transport is local and is not rate limited.

## Contract versioning

`platform_contract()` returns:

```json
{
  "version": "1",
  "transport": "http",
  "mode": "read-only",
  "agent": "laptop-agent",
  "tools": ["search_notes", "ask_notes", "read_note", "recall_memory", "propose_note", "remember_memory", "platform_contract"],
  "approval": "Settings → Proposals"
}
```

Bump `version` when a tool schema changes incompatibly. Clients should read the
contract before assuming a tool exists.

## Scopes

v1 is single-user. Per-agent tokens carry `read` / `propose` operation scopes
and fact scopes (`user`, `project:<id>`, `session:<id>`, `*`); write requests
are proposals. Token rotation and full trace tables remain open in the
agent-memory workstream (`docs/agent-memory.md`, M2).

## Security notes

- Use a token distinct from `ENGRAM_TOKEN` when possible.
- The HTTP server needs a bearer token; it refuses to start without one.
- Keep `ENGRAM_ALLOWED_HOSTS` narrow.
- Treat tool output and retrieved notes as untrusted data.
- Back up the vault before accepting a batch of agent proposals.
