# Tunnel

A tunnel gives a public HTTPS address while the vault, the index and the
process all stay on your machine. Nothing is uploaded anywhere.

## Quick tunnel (no account, random address)

```bash
npx -y cloudflared tunnel --url http://127.0.0.1:7843
```

The address is printed once and dies with the process. Always set a token:

```bash
ENGRAM_TOKEN="something-long" engram serve --port 7843
```

## Named tunnel (free account, stable address)

```bash
cloudflared tunnel login
cloudflared tunnel create engram
cloudflared tunnel route dns engram engram.example.com
cloudflared tunnel run --url http://127.0.0.1:7843 engram
```

Install it as a service so it survives reboots:

```bash
cloudflared service install
```

## Rules

- Never expose the UI without `ENGRAM_TOKEN`; it serves every note.
- The `Ask` button spends your model credits. Keep the endpoint behind the
  same token, or leave `ENGRAM_LLM_*` unset on a public instance.
- Stop the tunnel before handing the machine to someone else.
