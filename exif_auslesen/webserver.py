"""Weboberflaeche fuer "Exif auslesen" - laeuft nur lokal (127.0.0.1) und ist mit einem Zugangsschluessel geschuetzt.

Die Oberflaeche nutzt dieselben Funktionen wie das Terminal-Menue: planen() liest nur,
ausfuehren() kopiert erst nach deiner Bestaetigung. Originale werden nie veraendert.
"""
from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import __version__
from . import programm as P

TOKEN = secrets.token_urlsafe(24)
WEB = Path(__file__).resolve().parent / "web"
SERVER: dict = {"srv": None}
MONATE_ANZEIGE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
                  "November", "Dezember"]


class Auftrag:
    """Ein Hintergrundauftrag (Vorschau oder Kopieren) mit Fortschritt."""

    def __init__(self):
        self.lock = threading.Lock()
        self.art = ""
        self.laeuft = False
        self.text, self.i, self.n = "", 0, 0
        self.fehler = ""
        self.plan = None          # Ergebnis von planen()
        self.plan_id = ""
        self.plan_einst = None    # Einstellungen, fuer die der Plan gilt
        self.ergebnis = None      # Ergebnis von ausfuehren()

    def melde(self, text, i, n):
        self.text, self.i, self.n = text, i, n

    def starten(self, art, ziel):
        with self.lock:
            if self.laeuft:
                raise P.Fehler("Es läuft bereits ein Auftrag.")
            self.art, self.laeuft, self.fehler = art, True, ""
            self.text, self.i, self.n = "Start …", 0, 0

        def lauf():
            try:
                ziel()
            except P.Fehler as f:
                self.fehler = str(f)
            except Exception as f:  # noqa: BLE001
                self.fehler = f"Unerwarteter Fehler: {f}"
            finally:
                self.laeuft = False
        threading.Thread(target=lauf, daemon=True).start()

    def status(self):
        return {"art": self.art, "laeuft": self.laeuft, "text": self.text, "i": self.i, "n": self.n,
                "fehler": self.fehler}


AUFTRAG = Auftrag()


def _einst_schluessel(e):
    return (e.get("quellordner"), e.get("zielordner"), bool(e.get("monatsordner")), e.get("modus", "kopieren"))


def vorschau_json(pl: dict) -> dict:
    jahre = []
    for j in sorted(pl["je_jahr"], key=lambda x: (x == P.OHNE_DATUM, x)):
        jahre.append({"jahr": j, "anzahl": pl["je_jahr"][j],
                      "monate": [pl["je_monat"].get(j, {}).get(f"{m:02d}", 0) for m in range(1, 13)]})
    neu_je_jahr = {}
    for src, dst, status, i in pl["plan"]:
        if status == "neu" and P.art_von(src) != "begleit":   # wie die Spalte "Dateien": nur Fotos/Videos
            k = i["jahr"] or P.OHNE_DATUM
            neu_je_jahr[k] = neu_je_jahr.get(k, 0) + 1
    for j in jahre:
        j["neu"] = neu_je_jahr.get(j["jahr"], 0)
    return {"id": AUFTRAG.plan_id, "quelle": str(pl["quelle"]), "ziel": str(pl["ziel"]), "medien": pl["medien"],
            "begleit": pl["begleit"], "sonstige": len(pl["sonstige"]), "neu": pl["neu"], "vorhanden": pl["vorhanden"],
            "bytes_neu": pl["bytes_neu"], "groesse_neu": P.groesse(pl["bytes_neu"]), "frei": pl["frei"],
            "groesse_frei": P.groesse(pl["frei"]) if pl["frei"] is not None else "",
            "zu_wenig_platz": pl["frei"] is not None and pl["frei"] < pl["platz"] * 1.05,
            "aus_namen": pl["aus_namen"], "ohne_datum": pl["je_jahr"].get(P.OHNE_DATUM, 0),
            "doppelt": pl.get("doppelt", 0), "doppelt_beispiele": pl.get("doppelt_beispiele", []),
            "monatsordner": pl["monatsordner"], "jahre": jahre, "modus": pl["modus"],
            "gleiche_platte": pl["gleiche_platte"], "platz": pl["platz"], "groesse_platz": P.groesse(pl["platz"])}


def liste(jahr: str, grenze: int = 3000) -> dict:
    pl = AUFTRAG.plan
    if not pl:
        return {"dateien": [], "mehr": 0}
    zeilen = []
    for src, dst, status, i in pl["plan"]:
        if (i["jahr"] or P.OHNE_DATUM) != jahr:
            continue
        try:
            rel_q = str(src.relative_to(pl["quelle"]))
        except ValueError:
            rel_q = str(src)
        try:
            rel_z = str(dst.relative_to(pl["ziel"]))
        except ValueError:
            rel_z = str(dst)
        zeilen.append({"datei": rel_q, "ziel": rel_z, "monat": MONATE_ANZEIGE[int(i["monat"]) - 1] if i["monat"] else "",
                       "datum": i["datum"], "datum_aus": i["quelle_datum"], "kamera": i["kamera"],
                       "status": "neu" if status == "neu" else "doppelt (nur einmal)" if status == P.DOPPELT else "schon vorhanden",
                       "art": P.art_von(src)})
    return {"dateien": zeilen[:grenze], "mehr": max(0, len(zeilen) - grenze)}


def oeffnen(pfad: str):
    if not pfad or not os.path.exists(pfad):
        raise P.Fehler("Ordner bzw. Datei nicht gefunden.")
    if P.MAC:
        subprocess.run(["open", pfad])
    elif P.WINDOWS:
        os.startfile(pfad)  # type: ignore[attr-defined]
    else:
        subprocess.run(["xdg-open", pfad])


def einstellungen_setzen(body: dict) -> dict:
    e = P.lade_einstellungen()
    if "quellordner" in body:
        q = str(body["quellordner"] or "").strip().strip("'\"")
        if q and not Path(q).expanduser().is_dir():
            raise P.Fehler(f"Quellordner nicht gefunden: {q}")
        e["quellordner"] = str(Path(q).expanduser()) if q else ""
    if "zielordner" in body:
        z = str(body["zielordner"] or "").strip().strip("'\"")
        if z:
            zp = Path(z).expanduser()
            if not zp.exists():
                if not body.get("anlegen"):
                    raise P.Fehler(f"ANLEGEN:{zp}")
                zp.mkdir(parents=True)
            z = str(zp)
        e["zielordner"] = z
    if "monatsordner" in body:
        e["monatsordner"] = bool(body["monatsordner"])
    if "modus" in body:
        if body["modus"] == "verschieben":
            if body.get("bestaetigung") != P.BESTAETIGUNG:
                raise P.Fehler(f"Zum Einschalten des Verschiebens bitte das Wort {P.BESTAETIGUNG} eingeben.")
            e["modus"] = "verschieben"
        else:
            e["modus"] = "kopieren"
    P.speichere_einstellungen(e)
    return e


def api(methode: str, pfad: str, q: dict, body: dict):
    a = pfad.strip("/").split("/", 1)[1] if pfad.strip("/").count("/") else ""
    if a == "status":
        e = P.lade_einstellungen()
        pl = AUFTRAG.plan
        gueltig = pl is not None and AUFTRAG.plan_einst == _einst_schluessel(e)
        return {"version": __version__, "einstellungen": e, "exiftool": bool(P.finde_exiftool()),
                "bestaetigung": P.BESTAETIGUNG,
                "system": "macOS" if P.MAC else "Windows" if P.WINDOWS else "Linux",
                "dateimanager": "Finder" if P.MAC else "Explorer" if P.WINDOWS else "Dateimanager",
                "auftrag": AUFTRAG.status(), "vorschau": vorschau_json(pl) if gueltig else None,
                "ergebnis": AUFTRAG.ergebnis}
    if a == "einstellungen" and methode == "POST":
        return {"einstellungen": einstellungen_setzen(body)}
    if a == "waehlen" and methode == "POST":
        art = body.get("art")
        p = P.ordner_dialog("Quellordner mit den Fotos wählen" if art == "quelle" else "Zielordner für die sortierten Kopien wählen")
        if not p:
            return {"abgebrochen": True}
        return {"einstellungen": einstellungen_setzen({"quellordner" if art == "quelle" else "zielordner": p, "anlegen": True})}
    if a == "vorschau" and methode == "POST":
        e = P.lade_einstellungen()
        AUFTRAG.ergebnis = None

        def lauf():
            AUFTRAG.plan = None
            pl = P.planen(e, AUFTRAG.melde)
            AUFTRAG.plan, AUFTRAG.plan_einst = pl, _einst_schluessel(e)
            AUFTRAG.plan_id = secrets.token_hex(6)
        AUFTRAG.starten("vorschau", lauf)
        return {"ok": True}
    if a == "kopieren" and methode == "POST":
        e = P.lade_einstellungen()
        pl = AUFTRAG.plan
        if not pl or body.get("id") != AUFTRAG.plan_id or AUFTRAG.plan_einst != _einst_schluessel(e):
            raise P.Fehler("Die Vorschau ist nicht mehr aktuell – bitte neu erstellen.")
        if not pl["neu"]:
            raise P.Fehler("Es gibt nichts Neues zu kopieren.")
        bestaetigung = str(body.get("bestaetigung") or "")
        if pl["modus"] == "verschieben" and bestaetigung != P.BESTAETIGUNG:
            raise P.Fehler(f"Zum Verschieben bitte das Wort {P.BESTAETIGUNG} eingeben.")

        def lauf():
            AUFTRAG.ergebnis = P.ausfuehren(pl, AUFTRAG.melde, bestaetigung)
            AUFTRAG.plan = None           # nach dem Kopieren ist die Vorschau verbraucht
        AUFTRAG.starten("kopieren", lauf)
        return {"ok": True}
    if a == "liste":
        return liste(q.get("jahr", [""])[0])
    if a == "oeffnen" and methode == "POST":
        e = P.lade_einstellungen()
        was = body.get("was")
        ziel = {"quelle": e["quellordner"], "ziel": e["zielordner"],
                "bericht": (AUFTRAG.ergebnis or {}).get("bericht", "")}.get(was, "")
        if was == "jahr" and e["zielordner"]:
            ziel = os.path.join(e["zielordner"], str(body.get("jahr", "")))
        oeffnen(ziel)
        return {"ok": True}
    if a == "beenden" and methode == "POST":
        threading.Timer(0.3, lambda: SERVER["srv"].shutdown()).start()
        return {"ok": True}
    raise P.Fehler("Unbekannte Anfrage")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _senden(self, code, daten: bytes, typ: str):
        self.send_response(code)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(daten)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(daten)

    def _json(self, code, obj):
        self._senden(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _bearbeiten(self, methode):
        u = urlparse(self.path)
        if not u.path.startswith("/api/"):
            if methode != "GET":
                return self._json(405, {"fehler": "nicht erlaubt"})
            datei = {"/": "index.html", "/index.html": "index.html"}.get(u.path)
            if not datei:
                return self._senden(404, b"nicht gefunden", "text/plain")
            html = (WEB / datei).read_text(encoding="utf-8").replace("__TOKEN__", TOKEN).replace("__VERSION__", __version__)
            return self._senden(200, html.encode("utf-8"), "text/html; charset=utf-8")
        if not secrets.compare_digest(self.headers.get("X-Token", ""), TOKEN):
            return self._json(403, {"fehler": "Zugriff verweigert"})
        body = {}
        if methode == "POST":
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                return self._json(400, {"fehler": "ungültige Anfrage"})
        try:
            self._json(200, api(methode, u.path, parse_qs(u.query), body))
        except P.Fehler as f:
            self._json(400, {"fehler": str(f)})
        except Exception as f:  # noqa: BLE001
            self._json(500, {"fehler": f"Interner Fehler: {f}"})

    def do_GET(self):
        self._bearbeiten("GET")

    def do_POST(self):
        self._bearbeiten("POST")


def starten(port: int = 8770, browser: bool = True) -> int:
    srv = None
    for p in range(port, port + 30):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), Handler)
            port = p
            break
        except OSError:
            continue
    if srv is None:
        print("Kein freier Port gefunden.")
        return 1
    SERVER["srv"] = srv
    url = f"http://127.0.0.1:{port}/"
    print(f"\nExif auslesen {__version__} - Oberflaeche im Browser: {url}")
    print("Dieses Fenster bitte offen lassen. Beenden: Schaltflaeche 'Beenden' im Browser oder Ctrl+C.\n")
    if browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    srv.server_close()
    while AUFTRAG.laeuft:      # ein laufender Kopiervorgang wird sauber zu Ende gefuehrt
        time.sleep(0.5)
    print("Beendet.")
    return 0


if __name__ == "__main__":
    sys.exit(starten())
