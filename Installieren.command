#!/bin/bash
# =====================================================================
#  Exif auslesen – Installation (macOS)
#  Richtet alles Noetige NUR in diesem Ordner ein (keine Administratorrechte):
#    - Python 3.12 (ueber "uv", eigenstaendig, veraendert das System nicht)
#    - ExifTool (falls nicht vorhanden)
# =====================================================================
set -u
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR" || exit 1
VERSION="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$DIR/exif_auslesen/__init__.py")"
TOOLS="$DIR/tools"
mkdir -p "$TOOLS" "$DIR/vendor"
exec > >(tee -a "$DIR/installation.log") 2>&1

gruen() { printf "\033[32m%s\033[0m\n" "$*"; }
gelb()  { printf "\033[33m%s\033[0m\n" "$*"; }
rot()   { printf "\033[31m%s\033[0m\n" "$*"; }
ende()  { echo; read -r -p "Zum Schliessen Enter druecken ..." _; exit "${1:-0}"; }

echo "=================================================="
echo " Exif auslesen $VERSION – Installation"
echo " Ordner: $DIR"
echo "=================================================="
xattr -dr com.apple.quarantine "$DIR" 2>/dev/null || true
chmod +x "$DIR"/*.command 2>/dev/null || true

# ---------------------------------------------------------------- uv
UV="$(command -v uv || true)"
[ -z "$UV" ] && [ -x "$TOOLS/uv" ] && UV="$TOOLS/uv"
[ -z "$UV" ] && [ -x "$TOOLS/bin/uv" ] && UV="$TOOLS/bin/uv"
if [ -z "$UV" ]; then
  echo "-> Lade Installationshelfer 'uv' (Astral) ..."
  if curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="$TOOLS" UV_NO_MODIFY_PATH=1 INSTALLER_NO_MODIFY_PATH=1 sh; then
    if [ -x "$TOOLS/uv" ]; then UV="$TOOLS/uv"; else UV="$TOOLS/bin/uv"; fi
  else
    gelb "uv konnte nicht geladen werden - versuche vorhandenes Python."
  fi
fi

# ------------------------------------------------------------ Python
PY="$DIR/.venv/bin/python"
if [ -n "$UV" ]; then
  export UV_PYTHON_INSTALL_DIR="$TOOLS/python"
  export UV_PYTHON_INSTALL_BIN=0   # keine Python-Verknuepfungen ausserhalb des Programmordners
  echo "-> Installiere Python 3.12 (eigenstaendig in $TOOLS/python) ..."
  "$UV" python install 3.12 || { rot "Python-Installation fehlgeschlagen."; ende 1; }
  [ -x "$PY" ] || "$UV" venv --python 3.12 "$DIR/.venv" || { rot "Python-Umgebung konnte nicht erstellt werden."; ende 1; }
else
  SYS_PY="$(command -v python3 || true)"
  if [ -z "$SYS_PY" ] || ! "$SYS_PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)'; then
    rot "Kein geeignetes Python gefunden und keine Verbindung zu astral.sh."
    echo "Bitte Python von https://www.python.org/downloads/macos/ installieren und erneut starten."
    ende 1
  fi
  [ -x "$PY" ] || "$SYS_PY" -m venv "$DIR/.venv"
fi

# ---------------------------------------------------------- ExifTool
hat_exiftool() {
  ls "$DIR"/vendor/Image-ExifTool-*/exiftool >/dev/null 2>&1 && return 0
  command -v exiftool >/dev/null 2>&1 && return 0
  [ -x /opt/homebrew/bin/exiftool ] || [ -x /usr/local/bin/exiftool ]
}
if hat_exiftool; then
  gruen "ExifTool ist vorhanden."
else
  echo "-> Lade ExifTool (Phil Harvey) ..."
  VER="$(curl -fsSL https://exiftool.org/ver.txt 2>/dev/null | tr -d '[:space:]')"
  TMP="$(mktemp -d)"; OK=0
  if [ -n "$VER" ]; then
    for URL in "https://exiftool.org/Image-ExifTool-$VER.tar.gz" \
               "https://sourceforge.net/projects/exiftool/files/Image-ExifTool-$VER.tar.gz/download"; do
      if curl -fsSL -o "$TMP/et.tgz" "$URL" && tar -xzf "$TMP/et.tgz" -C "$DIR/vendor"; then OK=1; break; fi
    done
  fi
  if [ $OK -eq 0 ] && command -v brew >/dev/null 2>&1; then
    echo "-> Versuche Installation ueber Homebrew ..."
    brew install exiftool && OK=1
  fi
  rm -rf "$TMP"
  if hat_exiftool; then gruen "ExifTool installiert."; else
    rot "ExifTool konnte nicht installiert werden. Bitte von https://exiftool.org das macOS-Paket installieren."
  fi
fi

# --------------------------------------------------------- Selbsttest
echo
if "$PY" -m exif_auslesen selbsttest; then
  touch "$DIR/.installiert"
  gruen "Installation erfolgreich abgeschlossen."
  echo "Starten: Doppelklick auf 'Exif auslesen.command'."
  read -r -p "Jetzt starten? [J/n] " a
  if [[ ! "$a" =~ ^[nN] ]]; then exec "$DIR/Exif auslesen.command"; fi
  ende 0
else
  rot "Selbsttest mit Fehlern - Details siehe oben und in installation.log"
  ende 1
fi
