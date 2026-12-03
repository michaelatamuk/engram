# A deterministic demo: no model endpoint, no personal data.
$ErrorActionPreference = "Stop"
$Root = Split-Path (Split-Path $MyInvocation.MyCommand.Path) -Parent
$env:PYTHONPATH = "$Root\src"
if (-not $env:ENGRAM_HOME) {
  $env:ENGRAM_HOME = Join-Path $env:TEMP ("engram-demo-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
}
$env:ENGRAM_EMBED = "hash"
$env:ENGRAM_EMBED_DIM = "256"
if (-not $env:ENGRAM_LLM_BASE_URL) { $env:ENGRAM_LLM_BASE_URL = "http://127.0.0.1:9/v1" }

New-Item -ItemType Directory -Force -Path $env:ENGRAM_HOME | Out-Null
Copy-Item -Recurse -Force "$Root\examples\vault" "$env:ENGRAM_HOME\vault" -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path "$env:ENGRAM_HOME\vault\demo" | Out-Null
@"
# Why we dropped Kafka

We dropped Kafka because of operational cost. The queue was replaced with
SQLite-backed jobs for this single-user product.
"@ | Set-Content -Encoding utf8 "$env:ENGRAM_HOME\vault\demo\kafka.md"
@"
# Index storage decision

The index uses SQLite with WAL. The trade-off is a single writer, which is fine
for a personal knowledge base.
"@ | Set-Content -Encoding utf8 "$env:ENGRAM_HOME\vault\demo\storage.md"
@"
# Atlas rollout plan

The rollout runs in three waves: a small internal group, then the wider team,
then everyone.
"@ | Set-Content -Encoding utf8 "$env:ENGRAM_HOME\vault\demo\rollout.md"

Write-Host "vault: $env:ENGRAM_HOME\vault"
py -m engram ingest
py -m engram find "why did we drop kafka"
py -m engram find "index storage decision"
py -m engram find "rollout plan"
Write-Host ""
Write-Host "opening http://127.0.0.1:7850"
py -m engram serve --port 7850
