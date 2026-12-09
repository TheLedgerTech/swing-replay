@echo off
title Swing Replay - Both cameras at once
cd /d "%~dp0"
echo.
echo   ================================================
echo    Both cameras at once
echo   ================================================
echo.
echo   Close SwingReplay first if it's still open - a camera
echo   it's already using can't be checked here.
echo.
pause

if not exist "%~dp0both_cameras.py" (
    echo.
    echo   both_cameras.py isn't in this folder.
    echo   Put this .bat beside it and try again.
    echo.
    pause
    exit /b 1
)

rem --- find a Python, however it was installed -------------------------
set "PY="
python --version >nul 2>&1 && set "PY=python"
if not defined PY py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python310\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python310\python.exe"
if not defined PY if exist "C:\Python312\python.exe" set "PY=C:\Python312\python.exe"
if not defined PY if exist "C:\Python311\python.exe" set "PY=C:\Python311\python.exe"

if not defined PY (
    echo.
    echo   Python isn't installed, or Windows can't find it.
    echo.
    echo   If SwingReplay itself runs, Python IS there but isn't on the
    echo   PATH. Reinstall it from python.org and TICK the box that says
    echo   "Add Python to PATH" on the first screen.
    echo.
    pause
    exit /b 1
)

echo.
echo   Using: %PY%
echo.
%PY% "%~dp0both_cameras.py"

echo.
echo   ================================================
echo    Finished. The report was also saved to:
echo      %~dp0both_cameras_log.txt
echo   ================================================
echo.
pause
