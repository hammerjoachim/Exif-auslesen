@echo off
rem Exif auslesen - entfernt nur die Programmumgebung. Fotos, Kopien und Berichte bleiben erhalten.
cd /d "%~dp0"
set /p A=Programmumgebung entfernen? Fotos, Kopien und Berichte bleiben erhalten. [j/N]
if /i "%A%"=="j" (
  if exist ".venv" rmdir /s /q ".venv"
  if exist "tools" rmdir /s /q "tools"
  if exist "vendor" rmdir /s /q "vendor"
  if exist ".installiert" del ".installiert"
  echo Entfernt. Den Programmordner kannst du jetzt loeschen.
)
pause
