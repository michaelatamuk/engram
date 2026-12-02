[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root

function Step([string]$name, [scriptblock]$body) {
    Write-Host "== $name" -ForegroundColor Cyan
    & $body
    if ($LASTEXITCODE -ne 0) {
        throw "$name failed with exit code $LASTEXITCODE"
    }
}

try {
    $env:PYTHONPATH = "src"
    Step "ruff"  { py -m ruff check src tests eval }
    Step "mypy"  { py -m mypy }
    Step "tests" { py -m unittest discover -s tests -t . }

    if (Test-Path "web\package.json") {
        Push-Location web
        try {
            Step "web typecheck" { npm run typecheck }
            Step "web tests"     { npm run test }
        } finally {
            Pop-Location
        }
    } else {
        Write-Host "== web: no web/package.json yet, skipped" -ForegroundColor DarkGray
    }

    Write-Host "`nall checks passed" -ForegroundColor Green
    exit 0
} finally {
    Pop-Location
}
