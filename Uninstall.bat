@echo off
title PC Remote - Uninstall
echo Stopping PC Remote and removing it from Windows startup...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "Remove-Item (Join-Path ([Environment]::GetFolderPath('Startup')) 'PC Remote.vbs') -ErrorAction SilentlyContinue;" ^
  "Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { $p = Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue; if ($p -and $p.ProcessName -match '^pythonw?$') { Stop-Process -Id $p.Id -Force } };" ^
  "$ts = 'C:\Program Files\Tailscale\tailscale.exe'; if (Test-Path $ts) { & $ts serve --https=443 off 2>$null | Out-Null }"
echo.
echo Done. You can now delete this folder.
pause
