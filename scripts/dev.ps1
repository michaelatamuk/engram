[CmdletBinding()]
param([int]$Port = 7843)

$env:PYTHONPATH = "src"
$env:PYTHONIOENCODING = "utf-8"

py -m engram ingest
py -m engram serve --port $Port
