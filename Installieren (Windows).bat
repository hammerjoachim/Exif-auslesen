@echo off
rem Exif auslesen - Installation unter Windows (startet das PowerShell-Installationsskript)
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows\installieren.ps1"
