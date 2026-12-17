@echo off
setlocal
title AdGlance
where.exe wsl.exe >nul 2>&1
if errorlevel 1 goto :nowSL
wsl.exe --status >nul 2>&1
if errorlevel 1 goto :nowSL
echo Starting AdGlance in your default WSL distribution...
wsl.exe --cd "%~dp0." --exec /bin/bash ./start.sh
if errorlevel 1 goto :problem
exit /b 0

:nowSL
echo AdGlance needs Ubuntu or another Linux distribution on WSL2.
echo Follow the Windows setup steps in SETUP.md next to this file.
pause
exit /b 1

:problem
echo.
echo If the dashboard did not open, check the message above and read SETUP.md.
echo If you stopped it with Ctrl+C, you can close this window.
pause
exit /b 1
