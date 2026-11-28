#!/bin/bash
# Entfernt nur die Programmumgebung (Python, ExifTool-Kopie). Fotos, Kopien und Berichte bleiben unberuehrt.
DIR="$(cd "$(dirname "$0")" && pwd)"
echo "Exif auslesen in: $DIR"
read -r -p "Programmumgebung entfernen? Deine Fotos, Kopien und Berichte bleiben erhalten. [j/N] " a
if [[ "$a" =~ ^[jJyY] ]]; then
  rm -rf "$DIR/.venv" "$DIR/tools" "$DIR/vendor" "$DIR/.installiert"
  echo "Entfernt. Den Programmordner kannst du jetzt in den Papierkorb legen."
fi
read -r -p "Enter zum Schliessen ..." _
