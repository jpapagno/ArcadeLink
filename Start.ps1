param([switch]$Guests)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$options = if ($Guests) { @('--guests') } else { @() }
& .\.venv\Scripts\python.exe server.py @options
exit $LASTEXITCODE
