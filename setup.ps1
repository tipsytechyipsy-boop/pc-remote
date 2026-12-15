# PC Remote - one-click setup for Windows
# Installs everything PC Remote needs, starts it, and makes a QR code for your phone.
# Safe to run again any time (to update, repair, or make a new QR code).

$ErrorActionPreference = 'Continue'
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Here
$Port = 8765
$TsExe = 'C:\Program Files\Tailscale\tailscale.exe'
$SunExe = 'C:\Program Files\Sunshine\sunshine.exe'

function Title($t) { Write-Host ''; Write-Host "  $t" -ForegroundColor Cyan; Write-Host ('  ' + ('-' * $t.Length)) -ForegroundColor DarkGray }
function Ok($t)    { Write-Host "  [OK] $t" -ForegroundColor Green }
function Info($t)  { Write-Host "       $t" -ForegroundColor Gray }
function Warn($t)  { Write-Host "  [!]  $t" -ForegroundColor Yellow }
function Bad($t)   { Write-Host "  [X]  $t" -ForegroundColor Red }
function Ask($q)   { $a = Read-Host "  $q [Y/n]"; return ($a -eq '' -or $a -match '^[yY]') }
function Has($c)   { [bool](Get-Command $c -ErrorAction SilentlyContinue) }
function RefreshPath { $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User') }
function WingetInstall($id, $extra) {
  if (-not (Has 'winget')) { Bad "winget is missing. Install 'App Installer' from the Microsoft Store, then run setup again."; return $false }
  $wargs = @('install','--id',$id,'-e','--accept-package-agreements','--accept-source-agreements')
  if ($extra) { $wargs += $extra }
  & winget @wargs
  RefreshPath
  return $true
}

Clear-Host
Write-Host ''
Write-Host '   ____   ____   ____                       _       ' -ForegroundColor DarkYellow
Write-Host '  |  _ \ / ___| |  _ \ ___ _ __ ___   ___ | |_ ___ ' -ForegroundColor DarkYellow
Write-Host '  | |_) | |     | |_) / _ \ ''_ ` _ \ / _ \| __/ _ \' -ForegroundColor Red
Write-Host '  |  __/| |___  |  _ <  __/ | | | | | (_) | ||  __/' -ForegroundColor Red
Write-Host '  |_|    \____| |_| \_\___|_| |_| |_|\___/ \__\___|' -ForegroundColor Magenta
Write-Host ''
Write-Host '  Your PC, in your pocket. This takes about 5 minutes.' -ForegroundColor Gray

# ------------------------------------------------------------ 1. Python
Title '1/6  Python'
function FindPython {
  foreach ($c in @('python', 'py')) {
    if (Has $c) {
      try {
        $exe = (& $c -c "import sys; print(sys.executable) if sys.version_info >= (3, 9) else None" 2>$null | Select-Object -First 1)
        if ($exe -and (Test-Path $exe)) { return $exe.Trim() }
      } catch {}
    }
  }
  return $null
}
$Py = FindPython
if (-not $Py) {
  Warn 'Python is not installed. Installing Python 3.12 (a window may ask for permission)...'
  WingetInstall 'Python.Python.3.12' @('--scope','user','--override','/quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1') | Out-Null
  $Py = FindPython
}
if (-not $Py) { Bad 'Could not find Python. Install it from python.org (tick "Add python.exe to PATH"), then run setup again.'; return }
$Pyw = Join-Path (Split-Path $Py) 'pythonw.exe'
Ok "Python found: $Py"

# ------------------------------------------------------------ 2. Packages
Title '2/6  App packages'
& $Py -m pip install --upgrade --disable-pip-version-check -q -r requirements.txt
if ($LASTEXITCODE -ne 0) { Bad 'Installing packages failed. Check your internet connection and run setup again.'; return }
Ok 'Packages installed'

# ------------------------------------------------------------ 3. Tailscale
Title '3/6  Tailscale (use the app from anywhere)'
$TsName = $null
if (-not (Test-Path $TsExe)) {
  Info 'Tailscale lets your phone reach your PC privately from anywhere (free).'
  if (Ask 'Install Tailscale now?') { WingetInstall 'Tailscale.Tailscale' | Out-Null }
}
if (Test-Path $TsExe) {
  function TsState { try { (& $TsExe status --json 2>$null | Out-String | ConvertFrom-Json) } catch { $null } }
  $st = TsState
  while (-not $st -or $st.BackendState -ne 'Running') {
    Warn 'Tailscale is not signed in.'
    Info 'Click the Tailscale icon near the clock (bottom-right) and sign in. Use the SAME account on your phone.'
    Start-Process $TsExe -ArgumentList 'up' -WindowStyle Hidden -ErrorAction SilentlyContinue
    $r = Read-Host '  Press Enter once you have signed in (or type S to skip)'
    if ($r -match '^[sS]') { break }
    $st = TsState
  }
  if ($st -and $st.BackendState -eq 'Running') {
    $TsName = ($st.Self.DNSName).TrimEnd('.')
    Ok "Tailscale signed in as $TsName"
    $job = Start-Job { param($ts, $p) & $ts serve --bg $p 2>&1 } -ArgumentList $TsExe, $Port
    Wait-Job $job -Timeout 12 | Out-Null
    $out = (Receive-Job $job -Keep | Out-String)
    if ($out -match '(https://login\.tailscale\.com/\S+)') {
      Warn 'Tailscale needs you to turn on HTTPS once. Opening the page in your browser...'
      Start-Process $Matches[1]
      Info 'Sign in if asked, click ENABLE, then come back here.'
      Wait-Job $job -Timeout 300 | Out-Null
      $out = (Receive-Job $job -Keep | Out-String)
    }
    Remove-Job $job -Force -ErrorAction SilentlyContinue
    $serve = (& $TsExe serve status 2>&1 | Out-String)
    if ($serve -match "127\.0\.0\.1:$Port") { Ok "Private web address ready: https://$TsName" }
    else { Warn "Tailscale serve did not start. Later, run:  tailscale serve --bg $Port" }
  }
} else { Warn 'Skipped. The app will only work on your home Wi-Fi.' }

# ------------------------------------------------------------ 4. Sunshine
Title '4/6  Sunshine (stream your PC to your phone)'
if (Test-Path $SunExe) { Ok 'Sunshine is installed' }
else {
  Info 'Sunshine lets you see and control your whole PC (or play games) with the Moonlight app.'
  if (Ask 'Install Sunshine now?') {
    WingetInstall 'LizardByte.Sunshine' | Out-Null
    if (Test-Path $SunExe) {
      Ok 'Sunshine installed. Opening its setup page - create a username and password there.'
      Start-Process 'https://localhost:47990'
    }
  } else { Info 'Skipped. You can run setup again later to add it.' }
}

# ------------------------------------------------------------ 5. Firewall + startup
Title '5/6  Start PC Remote (and start it with Windows)'
if (-not (Get-NetFirewallRule -DisplayName 'PC Remote' -ErrorAction SilentlyContinue)) {
  Info 'Allowing PC Remote through the firewall on home Wi-Fi (Windows may ask for permission)...'
  try {
    Start-Process powershell -Verb RunAs -Wait -WindowStyle Hidden -ArgumentList "-NoProfile -Command New-NetFirewallRule -DisplayName 'PC Remote' -Direction Inbound -Protocol TCP -LocalPort $Port -Action Allow -Profile Private"
  } catch { Warn 'Firewall rule skipped. If your phone cannot connect on Wi-Fi, allow Python in Windows Firewall.' }
}
# stop any copy that's already running
Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
  $p = Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue
  if ($p -and $p.ProcessName -match '^pythonw?$') { Stop-Process -Id $p.Id -Force }
}
Start-Sleep -Milliseconds 800
# auto-start with Windows
$Startup = Join-Path ([Environment]::GetFolderPath('Startup')) 'PC Remote.vbs'
$q = [char]34
@(
  'Set sh = CreateObject("WScript.Shell")',
  "sh.CurrentDirectory = $q$Here$q",
  "sh.Run $q$q$q$Pyw$q$q $q$q$Here\server.py$q$q$q, 0, False"
) | Set-Content -Path $Startup -Encoding ASCII
Start-Process $Pyw -ArgumentList "`"$Here\server.py`"" -WorkingDirectory $Here -WindowStyle Hidden
$up = $false
foreach ($i in 1..20) {
  try { Invoke-WebRequest "http://127.0.0.1:$Port/" -UseBasicParsing -TimeoutSec 2 | Out-Null; $up = $true; break } catch { Start-Sleep -Milliseconds 700 }
}
if ($up) { Ok 'PC Remote is running, and will start automatically with Windows' }
else { Bad "PC Remote didn't start. Run this to see the error:  python `"$Here\server.py`""; return }

# ------------------------------------------------------------ 6. QR code
Title '6/6  Connect your phone'
& $Py "$Here\server.py" --setup-only
$Qr = Join-Path $Here 'setup-qr.png'
if (Test-Path $Qr) { Start-Process $Qr }

Write-Host ''
Write-Host '  ALL DONE!' -ForegroundColor Green
Write-Host ''
Write-Host '  On your phone:' -ForegroundColor White
if ($TsName) { Write-Host '   1. Install Tailscale and sign in with the SAME account (switch it ON).' -ForegroundColor Gray }
Write-Host '   2. Scan setup-qr.png (it just opened) with your camera.' -ForegroundColor Gray
Write-Host '   3. iPhone: open it in Safari > Share > Add to Home Screen.' -ForegroundColor Gray
Write-Host '      Android: tap "Install app" in the app (or Chrome menu > Install app).' -ForegroundColor Gray
Write-Host ''
Write-Host '  Keep setup-qr.png and SETUP-LINK.txt private - they unlock your PC.' -ForegroundColor Yellow
Write-Host ''
