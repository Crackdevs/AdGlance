@echo off
setlocal
title AdGlance - Seven-node Fiber devnet
cd /d "%~dp0" || exit /b 1
where.exe py >nul 2>&1
if errorlevel 1 goto :python
py -3 -B -u tools\native.py %*
goto :finish
:python
python -B -u tools\native.py %*
:finish
if errorlevel 1 (
 echo Check SETUP.md. This launcher never takes over occupied ports.
 pause
)
