@echo off
setlocal
title AdGlance - Local ad tests - 8767
cd /d "%~dp0" || exit /b 1
echo AdGlance - Local ad tests
echo Open http://127.0.0.1:8767/ when the dashboard starts.
echo Save your work before you press Ctrl+C to stop this server.
where.exe py >nul 2>&1
if errorlevel 1 goto :python
py -3 -B -u backend\server.py --editor-only --port 8767 --data "%LOCALAPPDATA%\AdGlance\Studies"
goto :finish
:python
python -B -u backend\server.py --editor-only --port 8767 --data "%LOCALAPPDATA%\AdGlance\Studies"
:finish
if errorlevel 1 (
 echo Check that Python 3.10 or later is installed and port 8767 is free.
 pause
)
