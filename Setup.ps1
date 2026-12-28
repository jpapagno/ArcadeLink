$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Check {
    if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE)" }
}
if (!(Test-Path .venv\Scripts\python.exe)) {
    python -m venv .venv
    Check
}
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
Check
New-Item -ItemType Directory -Force runtime | Out-Null
if (!(Test-Path runtime\parallel_n64_libretro.dll)) {
    $url = 'https://buildbot.libretro.com/nightly/windows/x86_64/latest/parallel_n64_libretro.dll.zip'
    Invoke-WebRequest $url -OutFile runtime\core.zip
    $hash = (Get-FileHash runtime\core.zip).Hash
    if ($hash -ne '0AB5850D7CFE6A4DA6E73B3B698F1DCDD81965FFAF53737596198798F973DD61') {
        throw "Libretro nightly changed. Review the new release and checksum before updating Setup.ps1."
    }
    Expand-Archive runtime\core.zip runtime
}
function Install-DolphinAsset($url, $name, $hash) {
    $archive = Join-Path runtime $name
    if (!(Test-Path $archive)) {
        Invoke-WebRequest $url -OutFile $archive
    }
    if ((Get-FileHash $archive).Hash -ne $hash) {
        throw "Dolphin archive changed. Review the new release and checksum before updating Setup.ps1."
    }
    Expand-Archive $archive runtime -Force
}
if (!(Test-Path runtime\dolphin_libretro.dll)) {
    Install-DolphinAsset 'https://buildbot.libretro.com/nightly/windows/x86_64/latest/dolphin_libretro.dll.zip' 'dolphin.zip' '590AF1F511344E8E346416454CED87101FFD8CF629EFFD2ED37A8F2D75C6AE59'
}
if (!(Test-Path runtime\dolphin-emu\Sys)) {
    Install-DolphinAsset 'https://buildbot.libretro.com/assets/system/Dolphin.zip' 'dolphin-sys.zip' '481CC55B92386BE155E70812B5E0DEB76A869BD6426714388F4DEC7214A7618B'
}
if (Get-Command npm.cmd -ErrorAction Ignore) {
    npm.cmd ci --no-audit --no-fund
} else {
    Invoke-WebRequest https://registry.npmjs.org/npm/-/npm-11.6.2.tgz -OutFile runtime\npm.tgz
    if ((Get-FileHash runtime\npm.tgz).Hash -ne '585F95094EE5CB2788EE11D90F2A518A7C9EF6E083FA141D0B63CA3383675A20') { throw 'Unexpected npm hash' }
    tar -xf runtime\npm.tgz -C runtime
    Check
    node runtime/package/bin/npm-cli.js ci --no-audit --no-fund
}
Check
node node_modules/esbuild/bin/esbuild app.tsx --bundle --minify --outfile=app.js
Check
