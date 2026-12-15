# PC Remote - one-line installer / updater
#   irm https://raw.githubusercontent.com/tipsytechyipsy-boop/pc-remote/main/install.ps1 | iex
# Downloads the latest PC Remote into %USERPROFILE%\PC-Remote and runs the setup.
# Running it again updates the app and keeps your settings and token.

$ErrorActionPreference = 'Stop'
$Repo = 'tipsytechyipsy-boop/pc-remote'
$Dest = Join-Path $env:USERPROFILE 'PC-Remote'
$Tmp  = Join-Path $env:TEMP ('pc-remote-' + [guid]::NewGuid().ToString('N'))

Write-Host ''
Write-Host '  Downloading PC Remote...' -ForegroundColor Cyan
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
New-Item -ItemType Directory -Path $Tmp -Force | Out-Null
$Zip = Join-Path $Tmp 'pc-remote.zip'
Invoke-WebRequest "https://github.com/$Repo/archive/refs/heads/main.zip" -OutFile $Zip -UseBasicParsing
Expand-Archive $Zip -DestinationPath $Tmp -Force
$Src = Get-ChildItem $Tmp -Directory | Select-Object -First 1

New-Item -ItemType Directory -Path $Dest -Force | Out-Null
# copy everything; your own config.json (token, folders) is never overwritten
Copy-Item (Join-Path $Src.FullName '*') $Dest -Recurse -Force
Remove-Item $Tmp -Recurse -Force -ErrorAction SilentlyContinue
Write-Host "  Installed to $Dest" -ForegroundColor Green

& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Dest 'setup.ps1')
