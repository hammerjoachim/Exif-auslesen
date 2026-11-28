#!/bin/bash
# Startet "Exif auslesen". Beim ersten Start wird automatisch alles Noetige installiert.
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR" || exit 1
if [ ! -f "$DIR/.installiert" ] || [ ! -x "$DIR/.venv/bin/python" ]; then
  echo "Erster Start - die Installation wird ausgefuehrt ..."
  exec bash "$DIR/Installieren.command"
fi
# caffeinate verhindert den Ruhezustand waehrend langer Kopiervorgaenge
if command -v caffeinate >/dev/null 2>&1; then
  caffeinate -dimsu "$DIR/.venv/bin/python" -m exif_auslesen "$@"
else
  "$DIR/.venv/bin/python" -m exif_auslesen "$@"
fi
echo
read -r -p "Zum Schliessen Enter druecken ..." _
