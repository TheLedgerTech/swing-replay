@echo off
title Swing Replay - What cameras does Windows see?
cd /d "%~dp0"
echo.
echo   ================================================
echo    Cameras Windows itself knows about
echo   ================================================
echo.
echo   This asks Windows directly, not through the app.
echo   If a camera isn't listed here, no software can use it.
echo.

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "Write-Output ''; Write-Output '--- Imaging devices ---';" ^
  "$d = Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.Class -in 'Camera','Image','Media' };" ^
  "if ($d) { $d | Select-Object Status, Class, FriendlyName | Format-Table -AutoSize | Out-String -Width 200 }" ^
  "else { Write-Output '  (none found)' };" ^
  "Write-Output '--- Anything with a problem ---';" ^
  "$p = Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.Status -ne 'OK' };" ^
  "if ($p) { $p | Select-Object Status, Class, FriendlyName | Format-Table -AutoSize | Out-String -Width 200 }" ^
  "else { Write-Output '  (nothing reporting a problem)' };" ^
  "Write-Output '--- USB cameras, with the port each sits on ---';" ^
  "$u = Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -like 'USB*' -and $_.Class -in 'Camera','Image','Media' };" ^
  "if ($u) { $u | Select-Object FriendlyName, InstanceId | Format-Table -AutoSize | Out-String -Width 200 }" ^
  "else { Write-Output '  (none found)' }" > devices_log.txt 2>&1

type devices_log.txt

echo.
echo   ================================================
echo    Saved to: %~dp0devices_log.txt
echo   ================================================
echo.
echo   Count the cameras listed above.
echo.
echo     Two listed, but the check found one
echo        - a driver or USB bandwidth problem, not a dead camera
echo.
echo     Only one listed
echo        - the second camera isn't reaching Windows at all.
echo          Swap its cable and port with the working one; that
echo          tells a dead camera from a dead port in one move.
echo.
pause
