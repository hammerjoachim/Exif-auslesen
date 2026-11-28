# Exif auslesen – Kurzanleitung

Das Programm liest aus vielen Fotos und Videos das **Aufnahmedatum** (Jahr und Monat) und legt **Kopien** nach
Jahr geordnet in einem Zielordner ab:

```
Zielordner/
  2018/
  2019/
  2021/
  Ohne_Datum/
  _Berichte/          <- CSV-Liste aller Dateien mit Jahr, Monat und Ziel
```

Auf Wunsch zusätzlich mit **Monatsordnern**: `2019/07_Juli/…`

## Sicherheit

- Die **Originale werden nur gelesen**. Sie werden nie verschoben, umbenannt, verändert oder gelöscht.
- Im Zielordner entstehen **Kopien**. Jede Kopie wird per **SHA-256** mit dem Original verglichen.
- Vorhandene Dateien werden **nie überschrieben**. Gibt es einen Namen schon mit anderem Inhalt, bekommt die
  Kopie `_2` angehängt.
- Kopiert wird erst, nachdem du die **Vorschau** gesehen und **bestätigt** hast.

## Installation (einmalig)

**Mac:** ZIP in den Benutzerordner entpacken, dann **`Installieren.command`** mit **Rechtsklick → Öffnen** starten.
Python und ExifTool werden **nur in diesem Ordner** eingerichtet; Administratorrechte sind nicht nötig.

**Windows 10/11:** ZIP mit Rechtsklick → „Alle extrahieren …“ entpacken, dann **`Installieren (Windows).bat`**
doppelklicken. Bei „Der Computer wurde durch Windows geschützt“: „Weitere Informationen“ → „Trotzdem ausführen“.

## Benutzen

1. Starten mit **`Exif auslesen.command`** (Mac) bzw. **`Exif auslesen (Windows).bat`**.
2. Beim ersten Start legst du einmal fest:
   - den **Quellordner** mit deinen Fotos (Unterordner werden mit durchsucht),
   - den **Zielordner** für die Jahresordner.

   Beide werden gespeichert (`Einstellungen.json` im Programmordner) und gelten beim nächsten Start wieder.
3. **„1 Fotos auslesen und einsortieren“** wählen. Die Vorschau zeigt je Jahr die Anzahl der Dateien und deren
   Verteilung auf die Monate. Mit **j** wird kopiert.

Weitere Menüpunkte: Quell- oder Zielordner ändern, **Monatsordner ein/aus**, Zielordner öffnen.

## Woher kommt das Datum?

1. aus den Metadaten der Datei (EXIF-Aufnahmedatum, bei Videos das Erstellungsdatum), gelesen mit ExifTool.
   Das klappt auch bei RAW (ARW, CR3, NEF …), HEIC und Videos.
2. fehlt es: aus einem Datum im **Dateinamen**, z. B. WhatsApp `IMG-20190714-WA0001.jpg`,
3. sonst kommt die Datei nach **`Ohne_Datum`**.

Das Änderungsdatum der Datei wird bewusst **nicht** verwendet, weil es sich beim Kopieren ändert.

**Begleitdateien** (`.xmp`, `.aae`) kommen in denselben Ordner wie ihr Foto. Andere Dateien (z. B. `.txt`) werden
nicht kopiert, stehen aber im Bericht.

## Neue Fotos dazu (z. B. monatlich)

Einfach neue Fotos in den Quellordner legen und wieder **„1“** wählen. Schon kopierte Dateien erkennt das Programm
und kopiert nur das Neue.

## Deinstallieren

`Deinstallieren.command` bzw. `Deinstallieren (Windows).bat` entfernt nur Python und ExifTool aus dem
Programmordner. Fotos, Kopien und Berichte bleiben erhalten.
