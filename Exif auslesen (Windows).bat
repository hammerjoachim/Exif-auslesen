@echo off
rem Exif auslesen - Start mit Oberflaeche im Browser. Dieses Fenster bitte offen lassen.
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
title Exif auslesen
set "PY="
for /d %%D in ("%~dp0tools\python\cpython-3.12*") do if exist "%%D\python.exe" set "PY=%%D\python.exe"
if not defined PY (
  echo Die Installation fehlt noch - starte die Installation ...
  call "%~dp0Installieren (Windows).bat"
  exit /b
)
if not exist ".installiert" (
  call "%~dp0Installieren (Windows).bat"
  exit /b
)
"%PY%" -m exif_auslesen web %*
echo.
pause
