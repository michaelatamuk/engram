[CmdletBinding()]
param()

# Drops the derived index only. The vault is never touched.
$env:PYTHONPATH = "src"
py -m engram reset
