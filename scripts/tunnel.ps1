[CmdletBinding()]
param([int]$Port = 7843)

# Public HTTPS address while the vault stays local. Set ENGRAM_TOKEN first.
npx -y cloudflared tunnel --url "http://127.0.0.1:$Port"
