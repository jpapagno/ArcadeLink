param([int]$Intervals = 30, [switch]$GameCube)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$py = '.\.venv\Scripts\python.exe'
if (Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction Ignore) {
    throw 'Close the local server before testing.'
}
$server = Start-Process $py -ArgumentList '-u server.py --test' -PassThru -WindowStyle Hidden -RedirectStandardError runtime/server.log
try {
    Start-Sleep -Seconds 3
    if ($GameCube) {
        & $py -u test.py $Intervals --gamecube
    } else {
        & $py -u test.py $Intervals
    }
    if ($LASTEXITCODE) { throw 'Browser test failed' }
} finally {
    if (!$server.HasExited) { taskkill.exe /PID $server.Id /T /F | Out-Null }
    Remove-Item runtime/test.url -ErrorAction Ignore
}
