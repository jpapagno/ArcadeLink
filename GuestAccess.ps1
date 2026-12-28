[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string[]]$Emails,
    [switch]$StartTunnel
)
$ErrorActionPreference = 'Stop'
$addresses = foreach ($entry in $Emails) {
    $address = $entry.Trim()
    if ($address -notmatch '^[a-zA-Z0-9][a-zA-Z0-9._+%-]*@[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)+$') {
        throw 'Use individual email addresses only. Wildcards and empty entries are rejected.'
    }
    $address
}
$addresses = @($addresses | Select-Object -Unique)
if (!$addresses.Count) { throw 'At least one email is required.' }
$arguments = @('tunnel', '--url', 'http://127.0.0.1:8766')
foreach ($address in $addresses) {
    $arguments += @('--allowed-mail', $address)
}
if (!$StartTunnel) {
    Write-Output "Preview only. Guest gateway on 127.0.0.1:8766. Allowed emails ($($addresses.Count))"
    $addresses
    return
}
$cli = (Get-Command cloudflared.exe -CommandType Application).Source
$versionText = & $cli --version
if ($LASTEXITCODE -ne 0 -or $versionText -notmatch 'version (\d+\.\d+\.\d+)' -or [version]$Matches[1] -lt [version]'2026.9.2') {
    throw 'Email restrictions require cloudflared 2026.9.2 or newer.'
}
& $cli @arguments
exit $LASTEXITCODE
