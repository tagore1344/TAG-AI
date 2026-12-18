@echo off
setlocal
title TAG AI Launcher
cd /d "%~dp0"

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Start_TAG_AI.ps1"
exit /b %ERRORLEVEL%
