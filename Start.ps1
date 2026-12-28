param([switch]$Guests)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if ($Guests) {
    & .\.venv\Scripts\python.exe server.py --guests
} else {
    & .\.venv\Scripts\python.exe server.py
}
exit $LASTEXITCODE
