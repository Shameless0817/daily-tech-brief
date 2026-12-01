@echo off
setlocal
pwsh.exe -NoProfile -File "%~dp0launch.ps1" -Action "%~1"
if errorlevel 1 pause
