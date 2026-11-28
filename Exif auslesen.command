#!/bin/bash
# Startet "Exif auslesen" mit Oberflaeche im Browser. Beim ersten Start wird alles Noetige installiert.
# Dieses Fenster offen lassen; beenden mit "Beenden" in der Oberflaeche.
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR" || exit 1
if [ ! -f "$DIR/.installiert" ] || [ ! -x "$DIR/.venv/bin/python" ]; then
  echo "Erster Start - die Installation wird ausgefuehrt ..."
  exec bash "$DIR/Installieren.command"
fi
# caffeinate verhindert den Ruhezustand waehrend langer Kopiervorgaenge
if command -v caffeinate >/dev/null 2>&1; then
  caffeinate -dimsu "$DIR/.venv/bin/python" -m exif_auslesen web "$@"
else
  "$DIR/.venv/bin/python" -m exif_auslesen web "$@"
fi
echo
read -r -p "Zum Schliessen Enter druecken ..." _
