[CmdletBinding()]
param(
    [ValidateNotNullOrEmpty()]
    [string[]]$Emails,
    [switch]$StartTunnel
)
$ErrorActionPreference = 'Stop'
$entries = $Emails
if (!$PSBoundParameters.ContainsKey('Emails')) {
    $list = Join-Path $PSScriptRoot 'guest-emails.txt'
    if (!(Test-Path -LiteralPath $list -PathType Leaf)) {
        throw 'Create guest-emails.txt beside GuestAccess.ps1 with one email per line.'
    }
    $entries = Get-Content -LiteralPath $list -Encoding utf8 | Where-Object { $_ -notmatch '^\s*(#|$)' }
}
$addresses = foreach ($entry in $entries) {
    $address = $entry.Trim()
    if ($address -notmatch '^[a-zA-Z0-9][a-zA-Z0-9._+%-]*@[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)+$') {
        throw 'Use individual email addresses only. Wildcards and empty entries are rejected.'
    }
    $address
}
$addresses = @($addresses | Select-Object -Unique)
if (!$addresses.Count) { throw 'Add at least one email to guest-emails.txt or pass -Emails.' }
$arguments = @('tunnel', '--url', 'http://127.0.0.1:8766')
foreach ($address in $addresses) {
    $arguments += @('--allowed-mail', $address)
}
if (!$StartTunnel) {
    Write-Output "Preview only. Guest gateway on 127.0.0.1:8766. Allowed emails ($($addresses.Count))"
    $addresses
    return
}
$cli = Join-Path $PSScriptRoot 'runtime/cloudflared.exe'
if (!(Test-Path -LiteralPath $cli -PathType Leaf)) {
    $cli = (Get-Command cloudflared.exe -CommandType Application).Source
}
$versionText = & $cli --version
if ($LASTEXITCODE -ne 0 -or $versionText -notmatch 'version (\d+\.\d+\.\d+)' -or [version]$Matches[1] -lt [version]'2026.9.2') {
    throw 'Email restrictions require cloudflared 2026.9.2 or newer.'
}
& $cli @arguments
exit $LASTEXITCODE
