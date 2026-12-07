"""Exif auslesen: Fotos und Videos nach Aufnahmejahr (und auf Wunsch Monat) in Ordner einsortieren.

Sicherheitsprinzip:
- Standard ist KOPIEREN: Die Originale im Quellordner werden nur gelesen und nie veraendert. Jede Kopie wird per
  SHA-256 mit dem Original verglichen.
- VERSCHIEBEN (spart bei grossen Datenmengen den doppelten Speicherplatz) muss ausdruecklich eingeschaltet und mit
  dem Wort VERSCHIEBEN bestaetigt werden, vor jedem Lauf erneut. Dabei gilt:
    * gleiche Festplatte: die Datei wird nur umgehaengt (Inhalt bleibt Byte fuer Byte gleich, kein Kopiervorgang);
    * andere Festplatte: erst kopieren, per SHA-256 pruefen, NUR bei Uebereinstimmung das Original entfernen;
    * jede Bewegung steht mit altem und neuem Pfad im Bericht (_Berichte), so ist alles nachvollziehbar.
- Vorhandene Dateien im Zielordner werden nie ueberschrieben. Liegt eine identische Datei schon im Ziel, bleibt das
  Original beim Verschieben unangetastet.
- Erst nach deiner ausdruecklichen Bestaetigung wird kopiert bzw. verschoben.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from . import __version__

APP = "Exif auslesen"
PROGRAMM_DIR = Path(__file__).resolve().parent.parent
EINSTELLUNGEN = PROGRAMM_DIR / "Einstellungen.json"
MAC = sys.platform == "darwin"
WINDOWS = sys.platform.startswith("win")

FOTOS = {"jpg", "jpeg", "jpe", "heic", "heif", "hif", "png", "tif", "tiff", "gif", "bmp", "webp", "avif",
         "dng", "arw", "srf", "sr2", "cr2", "cr3", "crw", "nef", "nrw", "orf", "rw2", "raf", "pef", "srw",
         "x3f", "3fr", "iiq", "erf", "mef", "mos", "rwl", "dcr", "kdc", "insp"}
VIDEOS = {"mov", "mp4", "m4v", "avi", "mts", "m2ts", "3gp", "mkv", "wmv", "mpg", "mpeg", "insv", "360", "lrv"}
BEGLEIT = {"xmp", "aae", "thm", "pp3", "dop"}
MONATE = ["Januar", "Februar", "Maerz", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
          "November", "Dezember"]
MONATE_KURZ = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]
OHNE_DATUM = "Ohne_Datum"
BERICHTE = "_Berichte"
# Datum im Dateinamen, z. B. IMG-20190714-WA0001.jpg (WhatsApp), Screenshot_2021-05-01, PXL_20230810_093000
DATUM_IM_NAMEN = re.compile(r"(?<!\d)((?:19|20)\d\d)[-_.]?(0[1-9]|1[0-2])[-_.]?(0[1-9]|[12]\d|3[01])(?!\d)")

# Zufaellige Kennungen im Dateinamen (UUIDs von Messengern/Apps, Pruefsummen) enthalten oft Ziffernfolgen, die wie ein
# Datum aussehen, z. B. e232c486-b869-4233-abfc-19040927a3f8.jpg -> "19040927". Sie werden vor der Suche entfernt.
_UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_WORT = re.compile(r"[0-9A-Za-z]+")
_HEX = re.compile(r"[0-9a-fA-F]+")
# Null-Daten: Datumsfeld leer -> 1.1.1904 (QuickTime/Mac) bzw. 1.1.1970 (Unix)
NULL_DATEN = {(1904, 1, 1), (1970, 1, 1)}


def _ohne_kennungen(name: str) -> str:
    s = _UUID.sub(" ", name)

    def weg(m):
        w = m.group()
        if len(w) >= 8 and _HEX.fullmatch(w) and any(c.isalpha() for c in w) and any(c.isdigit() for c in w):
            return " "
        return w
    return _WORT.sub(weg, s)


def datum_im_namen(name: str) -> tuple[str | None, str | None]:
    """(Jahr, Monat) aus einem Datum im Dateinamen, z. B. IMG-20190714-WA0001.jpg, Screenshot_2021-05-01,
    PXL_20230810_093000. Nur gueltige Kalendertage, nicht in der Zukunft, keine Null-Daten, keine Kennungen."""
    import datetime as _dt
    heute = _dt.date.today()
    for m in DATUM_IM_NAMEN.finditer(_ohne_kennungen(name)):
        j, mo, t = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            d = _dt.date(j, mo, t)
        except ValueError:
            continue
        if (j, mo, t) in NULL_DATEN or d > heute:
            continue
        return m.group(1), m.group(2)
    return None, None

# Reihenfolge: echtes Aufnahmedatum zuerst; das Dateidatum zaehlt nie (aendert sich beim Kopieren)
DATUM_TAGS = ["SubSecDateTimeOriginal", "DateTimeOriginal", "CreationDate", "CreateDate", "MediaCreateDate",
              "TrackCreateDate", "DateTimeCreated", "DateCreated", "DigitalCreationDateTime", "GPSDateTime"]

STANDARD = {"quellordner": "", "zielordner": "", "monatsordner": False, "modus": "kopieren"}
BESTAETIGUNG = "VERSCHIEBEN"      # muss zum Verschieben eingetippt werden
DOPPELT = "doppelt in der Quelle"
WARNUNG_VERSCHIEBEN = (
    "VERSCHIEBEN heisst: Die Originale werden aus dem Quellordner in die Jahresordner verlegt.\n"
    "Danach liegen sie NICHT mehr im Quellordner. Das spart den doppelten Speicherplatz.\n"
    "Sicherheit: Auf derselben Festplatte wird die Datei nur umgehaengt (Inhalt unveraendert). Auf eine andere\n"
    "Festplatte wird erst kopiert und per SHA-256 geprueft; nur bei Uebereinstimmung wird das Original entfernt.\n"
    "Jede Bewegung steht im Bericht. Empfehlung: Vorher eine Sicherung der Fotos haben.")


# ------------------------------------------------------------------ Anzeige
def farbe(code, t):
    return f"\033[{code}m{t}\033[0m" if sys.stdout.isatty() else t


def gruen(t): print(farbe(32, t))
def gelb(t): print(farbe(33, t))
def rot(t): print(farbe(31, t))
def fett(t): return farbe(1, t)


def frage(text, standard=False) -> bool:
    wahl = " [J/n] " if standard else " [j/N] "
    try:
        a = input(text + wahl).strip().lower()
    except EOFError:
        return standard
    if not a:
        return standard
    return a[0] in "jy"


def groesse(n: float) -> str:
    for e in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or e == "TB":
            return f"{n:.0f} {e}" if e == "B" else f"{n:.1f} {e}"
        n /= 1024
    return str(n)


def balken(i, n, text=""):
    if not sys.stdout.isatty() or n == 0:
        return
    b = int(30 * i / n)
    print(f"\r  [{'#' * b}{'.' * (30 - b)}] {i}/{n} {text[:40]:40}", end="", flush=True)
    if i >= n:
        print()


# ------------------------------------------------------------------ Einstellungen
def lade_einstellungen() -> dict:
    e = dict(STANDARD)
    try:
        e.update(json.loads(EINSTELLUNGEN.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    return e


def speichere_einstellungen(e: dict) -> None:
    EINSTELLUNGEN.write_text(json.dumps(e, indent=2, ensure_ascii=False), encoding="utf-8")


def ordner_dialog(titel: str) -> str | None:
    """Nur die Ordnerauswahl des Betriebssystems. None = abgebrochen oder nicht verfuegbar."""
    pfad = None
    try:
        if MAC:
            r = subprocess.run(["osascript", "-e", f'POSIX path of (choose folder with prompt "{titel}")'],
                               capture_output=True, text=True, timeout=600)
            pfad = r.stdout.strip() if r.returncode == 0 else None
            if r.returncode != 0 and "-128" in r.stderr:   # abgebrochen
                return None
        elif WINDOWS:
            skript = ("Add-Type -AssemblyName System.Windows.Forms;"
                      "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8;"
                      "$f = New-Object System.Windows.Forms.FolderBrowserDialog;"
                      f"$f.Description = '{titel}'; $f.ShowNewFolderButton = $true;"
                      "$o = New-Object System.Windows.Forms.Form -Property @{TopMost = $true};"
                      "if ($f.ShowDialog($o) -eq [System.Windows.Forms.DialogResult]::OK) { Write-Output $f.SelectedPath }")
            r = subprocess.run(["powershell", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-Command", skript],
                               capture_output=True, timeout=600)
            pfad = r.stdout.decode("utf-8", "replace").strip() or None
            if r.returncode == 0 and not pfad:
                return None
    except (OSError, subprocess.SubprocessError):
        pfad = None
    return pfad


def ordner_waehlen(titel: str) -> str | None:
    """Ordnerauswahl des Betriebssystems, sonst Eingabe des Pfads (Terminal)."""
    pfad = ordner_dialog(titel)
    if not pfad:
        try:
            pfad = input(f"{titel} – Pfad eingeben (oder Ordner ins Fenster ziehen), leer = abbrechen: ").strip()
        except EOFError:
            return None
        pfad = pfad.strip("'\"").replace("\\ ", " ") or None
    return pfad


# ------------------------------------------------------------------ ExifTool
def finde_exiftool() -> list[str] | None:
    if WINDOWS:
        exe = PROGRAMM_DIR / "vendor" / "exiftool" / "exiftool.exe"
        if exe.exists():
            return [str(exe)]
    else:
        for p in sorted((PROGRAMM_DIR / "vendor").glob("Image-ExifTool-*/exiftool"), reverse=True):
            return ["perl", str(p)] if shutil.which("perl") else [str(p)]
    for kand in ("exiftool", "/opt/homebrew/bin/exiftool", "/usr/local/bin/exiftool"):
        w = shutil.which(kand) or (kand if os.path.isfile(kand) else None)
        if w:
            return [w]
    return None


def exif_lesen(et: list[str], dateien: list[Path], melde=None) -> dict[str, dict]:
    """Metadaten in Stapeln lesen (schnell, auch bei vielen tausend Dateien). Nur lesend."""
    ergebnis: dict[str, dict] = {}
    stapel = 300
    for i in range(0, len(dateien), stapel):
        teil = dateien[i:i + stapel]
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt", delete=False) as f:
            f.write("\n".join(str(p) for p in teil))
            argdatei = f.name
        try:
            befehl = et + ["-charset", "filename=utf8", "-json", "-api", "QuickTimeUTC=1",
                           "-api", "LargeFileSupport=1", "-d", "%Y:%m:%d %H:%M:%S",
                           *[f"-{t}" for t in DATUM_TAGS], "-Make", "-Model", "-@", argdatei]
            r = subprocess.run(befehl, capture_output=True)
            try:
                daten = json.loads(r.stdout.decode("utf-8", "replace") or "[]")
            except ValueError:
                daten = []
            for d in daten:
                ergebnis[os.path.normcase(os.path.normpath(d.get("SourceFile", "")))] = d
        finally:
            os.unlink(argdatei)
        if melde:
            melde("Metadaten lesen", min(i + stapel, len(dateien)), len(dateien))
        else:
            balken(min(i + stapel, len(dateien)), len(dateien), "Metadaten lesen")
    return ergebnis


def datum_aus(meta: dict, name: str) -> tuple[str | None, str | None, str]:
    """(Jahr, Monat, Quelle). Quelle: EXIF-Feld, 'Dateiname' oder 'kein Datum'."""
    for tag in DATUM_TAGS:
        v = str(meta.get(tag) or "")
        m = re.match(r"((?:18|19|20)\d\d)[:\-](\d\d)[:\-](\d\d)", v)
        if m and 1 <= int(m.group(2)) <= 12 and m.group(1) != "0000" \
                and (int(m.group(1)), int(m.group(2)), int(m.group(3))) not in NULL_DATEN:   # leeres Datumsfeld
            return m.group(1), m.group(2), tag
    j, mo = datum_im_namen(name)
    if j:
        return j, mo, "Dateiname"
    return None, None, "kein Datum"


# ------------------------------------------------------------------ Dateien finden
def art_von(p: Path) -> str:
    e = p.suffix.lower().lstrip(".")
    return "foto" if e in FOTOS else "video" if e in VIDEOS else "begleit" if e in BEGLEIT else "sonstig"


def dateien_finden(quelle: Path, ziel: Path) -> list[Path]:
    out = []
    ziel_r = ziel.resolve()
    for root, dirs, files in os.walk(quelle):
        r = Path(root)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and (r / d).resolve() != ziel_r
                         and not d.endswith((".photoslibrary", ".app")))
        for f in sorted(files):
            if f.startswith(".") or f.lower() in ("thumbs.db", "desktop.ini"):
                continue
            out.append(r / f)
    return out


def zugehoerig(begleit: Path, medien: dict[tuple, Path]) -> Path | None:
    """Begleitdatei (IMG_1.JPG.xmp, IMG_1.xmp, IMG_1.AAE) -> zugehoerige Foto-/Videodatei im selben Ordner."""
    stamm = begleit.stem.lower()
    ordner = str(begleit.parent).lower()
    if (ordner, stamm) in medien:                       # IMG_1.JPG.xmp -> Stamm "img_1.jpg"
        return medien[(ordner, stamm)]
    kurz = stamm.split(".")[0]
    return medien.get((ordner, "#" + kurz))             # IMG_1.xmp -> irgendein IMG_1.*


# ------------------------------------------------------------------ Planen und Kopieren
def zielordner_fuer(ziel: Path, jahr, monat, monatsordner: bool) -> Path:
    if not jahr:
        return ziel / OHNE_DATUM
    if monatsordner:
        return ziel / jahr / f"{monat}_{MONATE[int(monat) - 1]}"
    return ziel / jahr


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def gleich(a: Path, b: Path) -> bool:
    """Identische Datei? Gleiche Groesse und gleicher Zeitstempel (die Kopie behaelt ihn) gilt als gleich,
    sonst entscheidet die SHA-256-Pruefsumme."""
    try:
        sa, sb = a.stat(), b.stat()
        if sa.st_size != sb.st_size:
            return False
        if abs(sa.st_mtime - sb.st_mtime) <= 2:
            return True
        return sha256(a) == sha256(b)
    except OSError:
        return False


def freier_name(ordner: Path, name: str, quelle: Path, belegt: set) -> tuple[Path, str]:
    """Zielpfad ohne Ueberschreiben. Rueckgabe (Pfad, 'neu' | 'schon vorhanden')."""
    p = ordner / name
    stamm, endung = os.path.splitext(name)
    i = 2
    while True:
        schluessel = os.path.normcase(str(p))
        if schluessel not in belegt:
            if not p.exists():
                belegt.add(schluessel)
                return p, "neu"
            if gleich(quelle, p):                         # identische Datei schon kopiert (z. B. frueherer Lauf)
                belegt.add(schluessel)
                return p, "schon vorhanden"
        p = ordner / f"{stamm}_{i}{endung}"
        i += 1


def gleiche_platte(a: Path, b: Path) -> bool:
    """Liegen beide Pfade auf demselben Laufwerk? (b darf noch nicht existieren: naechster vorhandener Elternordner)"""
    while not b.exists() and b.parent != b:
        b = b.parent
    try:
        return os.stat(a).st_dev == os.stat(b).st_dev
    except OSError:
        return False


def verschieben(src: Path, dst: Path) -> str:
    """Original an den Zielort verlegen. Gleiche Festplatte: umhaengen (Inhalt bleibt unveraendert).
    Andere Festplatte: kopieren, per SHA-256 pruefen und NUR dann das Original entfernen."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():                                  # nie ueberschreiben (macOS wuerde bei rename ersetzen)
        return "Fehler: Ziel existiert bereits – Original nicht angetastet"
    groesse_vorher = src.stat().st_size
    _entsperren(src)                                  # versehentlich "Geschuetzt": wie jedes andere Foto behandeln
    if gleiche_platte(src, dst.parent):
        try:
            os.rename(src, dst)
            if dst.exists() and dst.stat().st_size == groesse_vorher:
                return "verschoben"
            return "Fehler: verschobene Datei nicht pruefbar – bitte im Ziel nachsehen"
        except OSError:
            if dst.exists() or not src.exists():
                return "Fehler: verschobene Datei nicht pruefbar – bitte im Ziel nachsehen"
            # z. B. anderes Volume im selben Container: wie bei anderer Festplatte weiter
    s = kopieren(src, dst)
    if s != "kopiert":
        return s + " – Original nicht angetastet"
    _entsperren(src)
    src.unlink()                                       # erst NACH erfolgreicher SHA-256-Pruefung
    return "verschoben (kopiert, geprueft, Original entfernt)"


def ok_status(s: str) -> bool:
    return s == "kopiert" or s.startswith("verschoben")


def _kopie_ohne_sperren(src: Path, dst: Path) -> None:
    """Inhalt, Aenderungszeit und Rechte kopieren - ohne Datei-Kennzeichen. Fotos von Speicherkarten tragen oft
    das Archiv-Kennzeichen, in der Kamera geschuetzte eine Schreibsperre; beides fuehrte zu "Operation not permitted"."""
    import stat
    shutil.copyfile(src, dst)
    st = os.stat(src)
    try:
        os.chmod(dst, stat.S_IMODE(st.st_mode) | stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass
    os.utime(dst, ns=(st.st_atime_ns, st.st_mtime_ns))


def _entsperren(pfad: Path) -> None:
    """Schreibsperre einer KOPIE aufheben (nie fuer Originale)."""
    import stat
    try:
        st = os.lstat(pfad)
    except OSError:
        return
    sperren = getattr(stat, "UF_IMMUTABLE", 0) | getattr(stat, "UF_APPEND", 0)
    if hasattr(os, "chflags") and getattr(st, "st_flags", 0) & sperren:
        try:
            os.chflags(pfad, st.st_flags & ~sperren)
        except OSError:
            pass


def kopieren(src: Path, dst: Path) -> str:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if MAC:
        r = subprocess.run(["/bin/cp", "-c", "-p", str(src), str(dst)], capture_output=True)   # APFS-Klon, sonst Fehler
        if r.returncode == 0:
            _entsperren(dst)
        else:
            if dst.exists():
                _entsperren(dst)
                dst.unlink()                              # nur die eben angelegte unvollstaendige Kopie
            _kopie_ohne_sperren(src, dst)
    else:
        _kopie_ohne_sperren(src, dst)
    if sha256(src) != sha256(dst):
        _entsperren(dst)
        dst.unlink()                                      # fehlerhafte KOPIE entfernen (nie das Original)
        return "Fehler: Pruefsumme stimmt nicht"
    return "kopiert"


class Fehler(Exception):
    pass


def planen(e: dict, melde=None) -> dict:
    """Liest alle Dateien des Quellordners und plant die Ablage. Nur lesend - es wird nichts kopiert.
    melde(text, i, n): optionaler Fortschritt."""
    melde = melde or (lambda t, i, n: None)
    quelle, ziel = Path(e["quellordner"] or ""), Path(e["zielordner"] or "")
    if not e["quellordner"]:
        raise Fehler("Bitte zuerst den Quellordner festlegen.")
    if not quelle.is_dir():
        raise Fehler(f"Quellordner nicht gefunden: {quelle} (Festplatte angeschlossen?)")
    if not e["zielordner"]:
        raise Fehler("Bitte zuerst den Zielordner festlegen.")
    if quelle.resolve() == ziel.resolve():
        raise Fehler("Quell- und Zielordner dürfen nicht derselbe Ordner sein.")
    et = finde_exiftool()
    if not et:
        raise Fehler("ExifTool fehlt – bitte die Installation erneut ausführen.")
    melde("Dateien suchen", 0, 0)
    alle = dateien_finden(quelle, ziel)
    medien = [p for p in alle if art_von(p) in ("foto", "video")]
    begleit = [p for p in alle if art_von(p) == "begleit"]
    sonstige = [p for p in alle if art_von(p) == "sonstig"]
    meta = exif_lesen(et, medien, melde) if medien else {}

    # Plan: jede Foto-/Videodatei bekommt Jahr/Monat, Begleitdateien folgen ihrer Aufnahme
    nach_stamm: dict[tuple, Path] = {}
    info: dict[Path, dict] = {}
    for p in medien:
        m = meta.get(os.path.normcase(os.path.normpath(str(p))), {})
        jahr, monat, herkunft = datum_aus(m, p.name)
        info[p] = {"jahr": jahr, "monat": monat, "quelle_datum": herkunft,
                   "kamera": " ".join(x for x in (str(m.get("Make") or ""), str(m.get("Model") or "")) if x).strip(),
                   "datum": next((str(m[t]) for t in DATUM_TAGS if m.get(t)), "")}
        nach_stamm[(str(p.parent).lower(), p.name.lower())] = p
        nach_stamm.setdefault((str(p.parent).lower(), "#" + p.stem.lower()), p)
    belegt: set = set()
    plan = []   # (quelle, ziel, status, info)
    ziel_von: dict[Path, Path] = {}
    status_von: dict[Path, str] = {}
    # Fotos, die in der Quelle mehrfach identisch vorkommen (z. B. in "2014" und "2014-2021"), nur einmal ablegen.
    # Verglichen wird der Inhalt (SHA-256), nur bei gleicher Dateigroesse.
    stapel: dict[int, list[Path]] = defaultdict(list)
    pruefsummen: dict[Path, str] = {}

    def _h(x: Path) -> str:
        if x not in pruefsummen:
            pruefsummen[x] = sha256(x)
        return pruefsummen[x]
    reihe = sorted(medien, key=lambda x: (info[x]["jahr"] or "9999", info[x]["monat"] or "99", str(x)))
    for n, p in enumerate(reihe, 1):
        i = info[p]
        ordner = zielordner_fuer(ziel, i["jahr"], i["monat"], e["monatsordner"])
        z, status = freier_name(ordner, p.name, p, belegt)
        try:
            gr = p.stat().st_size
        except OSError:
            gr = -1
        if gr >= 0:
            frueher = next((q for q in stapel[gr] if _h(q) == _h(p)), None) if stapel.get(gr) else None
            stapel[gr].append(p)
            if frueher is not None and status == "neu":
                belegt.discard(os.path.normcase(str(z)))
                z, status = ziel_von[frueher], DOPPELT
                i = info[p] = dict(i, doppelt_von=str(frueher.relative_to(quelle)))
        ziel_von[p] = z
        status_von[p] = status
        plan.append((p, z, status, i))
        if n % 200 == 0:
            melde("Zielordner prüfen", n, len(reihe))
    for b in begleit:
        haupt = zugehoerig(b, nach_stamm)
        i = info[haupt] if haupt else {"jahr": None, "monat": None, "quelle_datum": "Begleitdatei ohne Foto", "kamera": "", "datum": ""}
        ordner = zielordner_fuer(ziel, i["jahr"], i["monat"], e["monatsordner"])
        name = b.name
        if haupt and ziel_von[haupt].name != haupt.name:
            # Foto bekam wegen eines gleichen Namens "_2": Begleitdatei passend benennen (IMG_2.JPG.xmp / IMG_2.xmp)
            neu_ = ziel_von[haupt]
            name = neu_.name + b.name[len(haupt.name):] if b.name.lower().startswith(haupt.name.lower()) \
                else neu_.stem + b.name[len(b.name.split(".")[0]):]
        if haupt and status_von.get(haupt) == DOPPELT:     # Begleitdatei eines doppelten Fotos: ebenfalls nicht
            z, status = ziel_von[haupt].parent / name, DOPPELT
        else:
            z, status = freier_name(ordner, name, b, belegt)
        plan.append((b, z, status, i))

    # Zusammenfassung
    neu = [x for x in plan if x[2] == "neu"]
    je_jahr = Counter((x[3]["jahr"] or OHNE_DATUM) for x in plan if art_von(x[0]) != "begleit")
    je_monat = defaultdict(Counter)
    for x in plan:
        if x[3]["jahr"] and art_von(x[0]) != "begleit":
            je_monat[x[3]["jahr"]][x[3]["monat"]] += 1
    bytes_neu = sum(x[0].stat().st_size for x in neu)
    modus = "verschieben" if e.get("modus") == "verschieben" else "kopieren"
    gleich_pl = gleiche_platte(quelle, ziel)
    # Verschieben auf derselben Festplatte braucht keinen zusaetzlichen Platz
    platz = 0 if modus == "verschieben" and gleich_pl else bytes_neu
    try:
        frei = shutil.disk_usage(ziel if ziel.exists() else ziel.parent).free
    except OSError:
        frei = None
    return {"quelle": quelle, "ziel": ziel, "plan": plan, "sonstige": sonstige,
            "medien": len(medien), "begleit": len(begleit), "neu": len(neu), "vorhanden": len(plan) - len(neu),
            "bytes_neu": bytes_neu, "frei": frei, "je_jahr": dict(je_jahr),
            "je_monat": {j: dict(m) for j, m in je_monat.items()},
            "aus_namen": sum(1 for x in plan if x[3]["quelle_datum"] == "Dateiname"),
            "doppelt": sum(1 for x in plan if x[2] == DOPPELT and art_von(x[0]) != "begleit"),
            "doppelt_beispiele": [f"{x[0].relative_to(quelle)} = {x[3].get('doppelt_von', '')}"
                                  for x in plan if x[2] == DOPPELT and art_von(x[0]) != "begleit"][:3],
            "monatsordner": e["monatsordner"], "modus": modus, "gleiche_platte": gleich_pl, "platz": platz}


def ausfuehren(pl: dict, melde=None, bestaetigung: str = "") -> dict:
    """Kopiert (Standard) bzw. verschiebt alle neuen Dateien des Plans – nur nach Bestaetigung.
    Verschieben nur, wenn zusaetzlich das Wort VERSCHIEBEN uebergeben wird."""
    melde = melde or (lambda t, i, n: None)
    verschiebe = pl.get("modus") == "verschieben"
    if verschiebe and bestaetigung != BESTAETIGUNG:
        raise Fehler(f"Zum Verschieben bitte das Wort {BESTAETIGUNG} eingeben.")
    neu = [x for x in pl["plan"] if x[2] == "neu"]
    ergebnis = {}
    for n, (src, dst, status, _) in enumerate(neu, 1):
        try:
            ergebnis[src] = verschieben(src, dst) if verschiebe else kopieren(src, dst)
        except OSError as fehler:
            ergebnis[src] = f"Fehler: {fehler}" + (" – Original nicht angetastet" if verschiebe and src.exists() else "")
        melde(src.name, n, len(neu))
    fehler = [str(s) for s, v in ergebnis.items() if not ok_status(v)]
    pfad = bericht(pl["ziel"], pl["plan"], ergebnis, pl["sonstige"], verschiebe)
    belassen = pl["vorhanden"] if verschiebe else 0
    return {"kopiert": len(neu) - len(fehler), "erledigt": len(neu) - len(fehler), "fehler": fehler,
            "bericht": str(pfad), "modus": pl.get("modus", "kopieren"), "belassen": belassen}


def auslesen(e: dict) -> None:
    """Ablauf im Terminal: Vorschau, Rueckfrage, Kopieren."""
    print(f"\nDurchsuche {e['quellordner']} ...")
    try:
        pl = planen(e, lambda t, i, n: balken(i, n, t) if n else None)
    except Fehler as f:
        return rot(str(f))
    print(f"  {pl['medien']} Fotos/Videos, {pl['begleit']} Begleitdateien, {len(pl['sonstige'])} sonstige Dateien (werden nicht kopiert)")
    if not pl["medien"]:
        return gelb("Keine Fotos oder Videos gefunden.")
    print("\n" + fett("Vorschau – so wird einsortiert:"))
    for jahr in sorted(pl["je_jahr"]):
        monate = "  ".join(f"{MONATE_KURZ[int(mo) - 1]} {n}" for mo, n in sorted(pl["je_monat"].get(jahr, {}).items())) \
            if jahr != OHNE_DATUM else "kein Aufnahmedatum gefunden"
        print(f"  {jahr:11} {pl['je_jahr'][jahr]:6} Dateien   {monate}")
    verschiebe = pl["modus"] == "verschieben"
    wort = "verschieben" if verschiebe else "kopieren"
    print(f"\n  Neu zu {wort}: {pl['neu']} Dateien ({groesse(pl['bytes_neu'])})"
          + (f" · schon vorhanden (identisch): {pl['vorhanden']}" if pl["vorhanden"] else ""))
    if pl["aus_namen"]:
        gelb(f"  {pl['aus_namen']} Datei(en) ohne Aufnahmedatum in der Datei: Jahr/Monat aus dem Dateinamen.")
    if pl["je_jahr"].get(OHNE_DATUM):
        gelb(f"  {pl['je_jahr'][OHNE_DATUM]} Datei(en) ganz ohne Datum kommen nach „{OHNE_DATUM}“.")
    print(f"  Ablage: {pl['ziel']}{os.sep}<Jahr>" + (f"{os.sep}<Monat>" if e["monatsordner"] else "") + f"{os.sep}<Dateiname>")
    if pl["frei"] is not None and pl["frei"] < pl["platz"] * 1.05:
        rot(f"  Achtung: Auf dem Ziel sind nur {groesse(pl['frei'])} frei!")
    if verschiebe:
        rot("  MODUS VERSCHIEBEN: Die Originale werden aus dem Quellordner in die Jahresordner verlegt.")
        print("  " + ("Gleiche Festplatte: kein zusaetzlicher Speicherplatz noetig, die Dateien werden nur umgehaengt."
                      if pl["gleiche_platte"] else
                      "Andere Festplatte: erst kopieren und per SHA-256 pruefen, dann das Original entfernen."))
        if pl["vorhanden"]:
            print(f"  {pl['vorhanden']} Original(e) mit identischer Datei im Ziel bleiben im Quellordner liegen.")
    if pl.get("doppelt"):
        gelb(f"  {pl['doppelt']} Foto(s) liegen in der Quelle mehrfach identisch und werden nur einmal abgelegt"
             f" (z. B. {'; '.join(pl['doppelt_beispiele'][:2])}).")
    else:
        print("  Die Originale bleiben unveraendert. Es werden nur Kopien angelegt.")
    if not pl["neu"]:
        gruen("\nAlles ist schon einsortiert – nichts zu tun.")
        bericht(pl["ziel"], pl["plan"], {}, pl["sonstige"], verschiebe)
        return
    bestaetigung = ""
    if verschiebe:
        try:
            bestaetigung = input(f"\nZum Verschieben das Wort {BESTAETIGUNG} eintippen (sonst wird nichts gemacht): ").strip()
        except EOFError:
            bestaetigung = ""
        if bestaetigung != BESTAETIGUNG:
            print("Nichts verschoben.")
            return
    elif not frage("\nJetzt kopieren?"):
        print("Nichts kopiert.")
        return
    erg = ausfuehren(pl, lambda t, i, n: balken(i, n, t), bestaetigung)
    if erg["fehler"]:
        rot(f"\n{erg['erledigt']} {'verschoben' if verschiebe else 'kopiert'}, {len(erg['fehler'])} Fehler – Details im Bericht."
            + (" Bei Fehlern bleibt das Original im Quellordner." if verschiebe else ""))
    elif verschiebe:
        gruen(f"\nFertig: {erg['erledigt']} Dateien in die Jahresordner verschoben. Alte und neue Pfade stehen im Bericht.")
    else:
        gruen(f"\nFertig: {erg['kopiert']} Dateien kopiert und per SHA-256 geprueft. Originale unveraendert.")
    print(f"Bericht: {erg['bericht']}")


def bericht(ziel: Path, plan, ergebnis: dict, sonstige: list[Path], verschiebe: bool = False) -> Path:
    """CSV-Liste (Numbers/Excel) aller Dateien mit Jahr, Monat, Datumsquelle und Ziel.
    Beim Verschieben steht hier der fruehere Ort jedes Originals (Spalte "Datei")."""
    d = ziel / BERICHTE
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"Exif_Bericht_{datetime.now():%Y-%m-%d_%H%M%S}.csv"
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Datei (vorheriger Ort)" if verschiebe else "Datei", "Art", "Jahr", "Monat", "Aufnahmedatum",
                    "Datum aus", "Kamera", "Ziel", "Status"])
        for src, dst, status, i in plan:
            if verschiebe:
                st = ergebnis.get(src, ("Original belassen – doppelt in der Quelle, nur einmal abgelegt" if status == DOPPELT
                                        else "Original belassen – identische Datei schon im Ziel") if status != "neu" else "nicht verschoben")
            else:
                st = ergebnis.get(src, ("doppelt in der Quelle – nur einmal abgelegt" if status == DOPPELT
                                        else "schon vorhanden (identisch)") if status != "neu" else "nicht kopiert")
            w.writerow([str(src), art_von(src), i["jahr"] or "", MONATE[int(i["monat"]) - 1] if i["monat"] else "",
                        i["datum"], i["quelle_datum"], i["kamera"], str(dst), st])
        for s in sonstige:
            w.writerow([str(s), "sonstig", "", "", "", "", "", "", "uebersprungen (keine Foto-/Videodatei)"])
    return p


# ------------------------------------------------------------------ Menue
def ordner_festlegen(e: dict, art: str) -> None:
    if art == "quelle":
        p = ordner_waehlen("Quellordner mit den Fotos waehlen")
    else:
        p = ordner_waehlen("Zielordner fuer die sortierten Kopien waehlen")
    if not p:
        return print("Keine Auswahl – unveraendert.")
    pfad = Path(p).expanduser()
    if art == "quelle" and not pfad.is_dir():
        return rot(f"Ordner nicht gefunden: {pfad}")
    if art == "ziel" and not pfad.exists():
        if not frage(f"Den Ordner „{pfad}“ gibt es noch nicht. Anlegen?", True):
            return
        pfad.mkdir(parents=True)
    e["quellordner" if art == "quelle" else "zielordner"] = str(pfad)
    speichere_einstellungen(e)
    gruen("Gespeichert.")


def selbsttest() -> int:
    et = finde_exiftool()
    print(f"{APP} {__version__}")
    print("Python  :", sys.version.split()[0])
    if not et:
        rot("ExifTool: fehlt")
        return 1
    r = subprocess.run(et + ["-ver"], capture_output=True, text=True)
    print("ExifTool:", r.stdout.strip() or r.stderr.strip())
    return 0 if r.returncode == 0 else 1


def menue() -> None:
    e = lade_einstellungen()
    print(fett(f"\n{APP} {__version__}") + " – Fotos und Videos nach Aufnahmejahr einsortieren")
    print("Die Originale werden nur gelesen. Es werden Kopien angelegt, erst nach deiner Bestaetigung.")
    if not e["quellordner"]:
        print("\nZuerst den Quellordner festlegen (dort liegen deine Fotos):")
        ordner_festlegen(e, "quelle")
    if e["quellordner"] and not e["zielordner"]:
        print("\nJetzt den Zielordner festlegen (dort entstehen die Jahresordner):")
        ordner_festlegen(e, "ziel")
    while True:
        print("\n" + "-" * 60)
        print(f"Quellordner : {e['quellordner'] or '– nicht festgelegt –'}")
        print(f"Zielordner  : {e['zielordner'] or '– nicht festgelegt –'}")
        print(f"Ablage      : <Jahr>{'/<Monat>' if e['monatsordner'] else ''}   (Monatsordner: {'ein' if e['monatsordner'] else 'aus'})")
        if e.get("modus") == "verschieben":
            rot("Modus       : VERSCHIEBEN – die Originale werden in die Jahresordner verlegt")
        else:
            print("Modus       : Kopieren – die Originale bleiben unveraendert")
        print("-" * 60)
        print("  1  Fotos auslesen und einsortieren (mit Vorschau)")
        print("  2  Quellordner aendern")
        print("  3  Zielordner aendern")
        print("  4  Monatsordner ein-/ausschalten")
        print("  5  Zielordner im " + ("Finder" if MAC else "Explorer" if WINDOWS else "Dateimanager") + " oeffnen")
        print("  6  Modus wechseln: " + ("zurueck zu Kopieren" if e.get("modus") == "verschieben" else "Verschieben (spart Speicherplatz)"))
        print("  0  Beenden")
        try:
            w = input("Auswahl: ").strip()
        except EOFError:
            return
        if w == "1":
            auslesen(e)
        elif w == "2":
            ordner_festlegen(e, "quelle")
        elif w == "3":
            ordner_festlegen(e, "ziel")
        elif w == "4":
            e["monatsordner"] = not e["monatsordner"]
            speichere_einstellungen(e)
            gruen("Monatsordner " + ("eingeschaltet: <Jahr>/<MM_Monat>" if e["monatsordner"] else "ausgeschaltet: nur <Jahr>"))
        elif w == "5" and e["zielordner"]:
            z = e["zielordner"]
            if MAC:
                subprocess.run(["open", z])
            elif WINDOWS:
                os.startfile(z)  # type: ignore[attr-defined]
        elif w == "6":
            modus_wechseln(e)
        elif w in ("0", "q"):
            return


def modus_wechseln(e: dict) -> None:
    if e.get("modus") == "verschieben":
        e["modus"] = "kopieren"
        speichere_einstellungen(e)
        return gruen("Modus: Kopieren – die Originale bleiben unveraendert.")
    print()
    rot(WARNUNG_VERSCHIEBEN)
    try:
        a = input(f"\nZum Einschalten das Wort {BESTAETIGUNG} eintippen: ").strip()
    except EOFError:
        a = ""
    if a != BESTAETIGUNG:
        return print("Nicht eingeschaltet – es bleibt beim Kopieren.")
    e["modus"] = "verschieben"
    speichere_einstellungen(e)
    rot("Modus: VERSCHIEBEN. Vor jedem Lauf wird noch einmal nachgefragt.")


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "web":           # Oberflaeche im Browser
        from .webserver import starten
        return starten(browser="--kein-browser" not in sys.argv)
    if len(sys.argv) > 1 and sys.argv[1] == "selbsttest":
        return selbsttest()
    if len(sys.argv) > 1 and sys.argv[1] == "auslesen":    # ohne Menue (z. B. fuer Automatisierung)
        auslesen(lade_einstellungen())
        return 0
    try:
        menue()
    except KeyboardInterrupt:
        print("\nAbgebrochen.")
    return 0
