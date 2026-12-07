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

Standard ist **Kopieren**:

- Die **Originale werden nur gelesen**. Sie werden nie verschoben, umbenannt, verändert oder gelöscht (außer du schaltest ausdrücklich „Verschieben“ ein, siehe unten).
- Im Zielordner entstehen **Kopien**. Jede Kopie wird per **SHA-256** mit dem Original verglichen.
- Vorhandene Dateien werden **nie überschrieben**. Gibt es einen Namen schon mit anderem Inhalt, bekommt die
  Kopie `_2` angehängt.
- Kopiert wird erst, nachdem du die **Vorschau** gesehen und **bestätigt** hast.

## Verschieben statt Kopieren (große Datenmengen)

Beim Kopieren braucht das Ziel so viel freien Platz wie die Fotos groß sind. Bei großen Datenmengen kannst du deshalb
auf **Verschieben** umstellen: Die Originale werden dann aus dem Quellordner in die Jahresordner verlegt.

- **Einschalten** nur mit Sicherheitsabfrage: in der Oberfläche **„Verschieben“** wählen und das Wort **VERSCHIEBEN**
  eintippen (im Textmenü Punkt **6**). Zurück auf Kopieren geht jederzeit ohne Rückfrage.
- **Vor jedem Lauf** wird noch einmal nachgefragt, wieder mit dem Wort **VERSCHIEBEN**. Ein roter Hinweis zeigt, dass
  der Modus eingeschaltet ist.
- **Gleiche Festplatte:** Die Datei wird nur umgehängt. Ihr Inhalt bleibt Byte für Byte gleich, und es wird **kein
  zusätzlicher Platz** gebraucht.
- **Andere Festplatte:** Erst wird kopiert und per SHA-256 geprüft. **Nur wenn alles übereinstimmt**, wird das Original
  entfernt. Bei einem Fehler bleibt das Original liegen.
- Nichts wird überschrieben. Liegt eine identische Datei schon im Ziel, bleibt das Original im Quellordner liegen.
- Der **Bericht** in `_Berichte` enthält zu jeder Datei den **vorherigen Ort** und den neuen Ort.
- Leere Unterordner im Quellordner bleiben stehen.
- **Empfehlung:** Vorher eine Sicherung der Fotos haben.

## Installation (einmalig)

**Mac:** ZIP in den Benutzerordner entpacken, dann **`Installieren.command`** mit **Rechtsklick → Öffnen** starten.
Python und ExifTool werden **nur in diesem Ordner** eingerichtet; Administratorrechte sind nicht nötig.

**Windows 10/11:** ZIP mit Rechtsklick → „Alle extrahieren …“ entpacken, dann **`Installieren (Windows).bat`**
doppelklicken. Das geht auch auf einer externen Festplatte (auch exFAT); der Laufwerksbuchstabe ist egal. Bei „Der Computer wurde durch Windows geschützt“: „Weitere Informationen“ → „Trotzdem ausführen“.

## Benutzen (Oberfläche im Browser)

1. Starten mit **`Exif auslesen.command`** (Mac) bzw. **`Exif auslesen (Windows).bat`**. Es öffnet sich ein
   Terminalfenster (bitte offen lassen) und danach die Oberfläche im Browser.
2. **Ordner festlegen:** Mit **„Wählen …“** den **Quellordner** mit deinen Fotos (Unterordner werden mit durchsucht)
   und den **Zielordner** für die Jahresordner wählen. Du kannst den Pfad auch eintippen oder einfügen. Gibt es den
   Zielordner noch nicht, fragt das Programm, ob es ihn anlegen soll. Beide Ordner werden gespeichert
   (`Einstellungen.json` im Programmordner) und gelten beim nächsten Start wieder.
   Mit dem Häkchen **„Monatsordner“** entstehen zusätzlich `2019/07_Juli/…`.
3. **„Fotos auslesen und Vorschau zeigen“**: Das Programm liest alle Aufnahmedaten (mit Fortschrittsbalken) und
   zeigt je Jahr die Zahl der Dateien, davon neu, und eine Monatsübersicht. Ein Klick auf ein Jahr listet die
   einzelnen Dateien mit Datum und Ablageort. Hinweise warnen bei fehlendem Datum oder zu wenig Platz.
   **Es wird noch nichts kopiert.**
4. **„… Dateien kopieren“** und bestätigen. Danach: **„Zielordner öffnen“** oder **„Bericht öffnen (CSV)“**.
5. Zum Schluss oben rechts **„Beenden“**.

**Ohne Browser:** `Exif auslesen Terminal.command` bzw. `Exif auslesen Terminal (Windows).bat` startet dasselbe
als Textmenü im Terminal.

## Woher kommt das Datum?

1. aus den Metadaten der Datei (EXIF-Aufnahmedatum, bei Videos das Erstellungsdatum), gelesen mit ExifTool.
   Das klappt auch bei RAW (ARW, CR3, NEF …), HEIC und Videos.
2. fehlt es: aus einem Datum im **Dateinamen**, z. B. WhatsApp `IMG-20190714-WA0001.jpg`,
3. sonst kommt die Datei nach **`Ohne_Datum`**.

Liegt ein Foto im Quellordner **mehrfach identisch** vor (z. B. in `2014` und `2014-2021`, auch unter anderem Namen), wird es nur **einmal** abgelegt. Die weiteren Exemplare stehen im Bericht als „doppelt in der Quelle“; beim Verschieben bleiben sie im Quellordner liegen.

Zufällige Kennungen im Dateinamen (z. B. `e232c486-b869-4233-abfc-19040927a3f8.jpg` von Messengern) gelten **nicht** als Datum.
Ebenso ein leeres Datumsfeld, das manche Geräte als 1.1.1904 bzw. 1.1.1970 speichern (bis Version 1.2.3 landeten solche Dateien im Ordner `1904`).

Das Änderungsdatum der Datei wird bewusst **nicht** verwendet, weil es sich beim Kopieren ändert.

**Begleitdateien** (`.xmp`, `.aae`) kommen in denselben Ordner wie ihr Foto. Andere Dateien (z. B. `.txt`) werden
nicht kopiert, stehen aber im Bericht.

## Geschützte Fotos

Versehentlich geschützte Fotos („Geschützt“ im Finder oder in der Kamera geschützt) werden wie alle anderen behandelt.
Die Kopien tragen keinen Schutz. Beim **Verschieben** wird der Schutz aufgehoben, damit das Foto verlegt werden kann.

## Zusammen mit dem Foto-Archiv

Wähle als **Zielordner einen Ordner im Archiv des Foto-Archivs**, z. B. `/Volumes/G-DRIVE/Reisen/Fotos`. Das Foto-Archiv
(ab Version 2.2) erkennt die Ausgabe von „Exif auslesen“ an den Jahresordnern und am Exif-Bericht automatisch als
**📷 Fotos**. Es zeigt in der Übersicht pro Jahr eine Zeile mit den Monaten, nimmt Jahr und Monat notfalls aus den
Ordnernamen und lässt `_Berichte` aus. Kommen Fotos dazu: erst hier **„Fotos auslesen“**, dann im Foto-Archiv
**„＋ Neue Fotos ergänzen“**.

## Neue Fotos dazu (z. B. monatlich)

Einfach neue Fotos in den Quellordner legen und wieder **„1“** wählen. Schon kopierte Dateien erkennt das Programm
und kopiert nur das Neue.

## Deinstallieren

`Deinstallieren.command` bzw. `Deinstallieren (Windows).bat` entfernt nur Python und ExifTool aus dem
Programmordner. Fotos, Kopien und Berichte bleiben erhalten.
