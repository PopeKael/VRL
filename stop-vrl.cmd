@echo off
powershell.exe -NoProfile -File "%~dp0scripts\stop-vrl.ps1" %*
if errorlevel 1 pause
