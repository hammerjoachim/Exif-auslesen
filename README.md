# Exif auslesen

Liest aus vielen Fotos und Videos das **Aufnahmejahr und den Aufnahmemonat** und legt **Kopien** nach Jahr geordnet
ab (auf Wunsch mit Monatsordnern). Der Quellordner wird einmal festgelegt und gemerkt.

Standard ist **Kopieren**: Die Originale bleiben unverändert, erst nach deiner Bestätigung entstehen Kopien, jede
wird per SHA-256 geprüft. Für große Datenmengen gibt es **Verschieben** (spart den doppelten Speicherplatz), nur nach
ausdrücklicher Sicherheitsabfrage.

Läuft auf **macOS** und **Windows 10/11**. Python und ExifTool werden nur im Programmordner eingerichtet.

## Download

Jede ZIP-Datei ist eine **vollständige, eigenständige Installation**.

| Version | Inhalt | Download | Versionszweig |
|---|---|---|---|
| **1.2.7** (aktuell) | Installer (Mac und Windows): ExifTool-Download mit Zeitgrenzen und Fortschrittsanzeige, vier Quellen – kein endloses Warten mehr | [Exif-auslesen-1.2.7.zip](downloads/Exif-auslesen-1.2.7.zip?raw=true) | [version-1.2.7](../../tree/version-1.2.7) |
| **1.2.6** | Fotos, die im Quellordner mehrfach identisch liegen (z. B. in 2014 und 2014-2021, auch unter anderem Namen), werden nur einmal abgelegt; Hinweis in der Vorschau, Vermerk im Bericht, beim Verschieben bleiben die Doppelten im Quellordner | [Exif-auslesen-1.2.6.zip](downloads/Exif-auslesen-1.2.6.zip?raw=true) | [version-1.2.6](../../tree/version-1.2.6) |
| **1.2.5** | Windows-Installer: ExifTool-Download robuster (curl.exe, drei Quellen inkl. SourceForge-Spiegel, verständliche Fehlermeldungen) | [Exif-auslesen-1.2.5.zip](downloads/Exif-auslesen-1.2.5.zip?raw=true) | [version-1.2.5](../../tree/version-1.2.5) |
| **1.2.4** | Datum: zufällige Kennungen im Dateinamen (z. B. Messenger-UUIDs) und leere Datumsfelder (1.1.1904 / 1.1.1970) werden nicht mehr als Datum gewertet – solche Dateien kommen nach Ohne_Datum statt nach 1904 | [Exif-auslesen-1.2.4.zip](downloads/Exif-auslesen-1.2.4.zip?raw=true) | [version-1.2.4](../../tree/version-1.2.4) |
| **1.2.3** | Versehentlich geschützte Fotos werden wie alle anderen behandelt, auch beim Verschieben | [Exif-auslesen-1.2.3.zip](downloads/Exif-auslesen-1.2.3.zip?raw=true) | [version-1.2.3](../../tree/version-1.2.3) |
| **1.2.2** | Fehler „Operation not permitted“ beim Kopieren von Fotos mit Archiv- bzw. Sperr-Kennzeichen (z. B. von der Speicherkarte oder in der Kamera geschützt) behoben | [Exif-auslesen-1.2.2.zip](downloads/Exif-auslesen-1.2.2.zip?raw=true) | [version-1.2.2](../../tree/version-1.2.2) |
| **1.2.1** | Windows: Installation auch auf externen Festplatten mit exFAT (Fehler „Failed to create Python minor version link directory“ behoben), Laufwerksbuchstabe egal | [Exif-auslesen-1.2.1.zip](downloads/Exif-auslesen-1.2.1.zip?raw=true) | [version-1.2.1](../../tree/version-1.2.1) |
| **1.2.0** | **Verschieben statt Kopieren** für große Datenmengen (spart den doppelten Speicherplatz): nur nach Sicherheitsabfrage mit dem Wort VERSCHIEBEN, vor jedem Lauf erneut; gleiche Festplatte = nur umhängen, andere Festplatte = kopieren, prüfen, dann Original entfernen; alter und neuer Ort im Bericht | [Exif-auslesen-1.2.0.zip](downloads/Exif-auslesen-1.2.0.zip?raw=true) | [version-1.2.0](../../tree/version-1.2.0) |
| **1.1.0** | **Weboberfläche im Browser**: Ordner wählen, Vorschau mit Jahres- und Monatsübersicht, Dateiliste je Jahr, Kopieren mit Fortschritt, Bericht öffnen; Textmenü weiterhin über „Exif auslesen Terminal“ | [Exif-auslesen-1.1.0.zip](downloads/Exif-auslesen-1.1.0.zip?raw=true) | [version-1.1.0](../../tree/version-1.1.0) |
| **1.0.0** | Erste Version: Ablage nach Jahr (optional Monat), Datum aus EXIF bzw. Dateiname, Vorschau vor dem Kopieren, SHA-256-Prüfung, CSV-Bericht, Mac und Windows | [Exif-auslesen-1.0.0.zip](downloads/Exif-auslesen-1.0.0.zip?raw=true) | [version-1.0.0](../../tree/version-1.0.0) |

Passt zum **Foto-Archiv** (ab 2.2): Liegt der Zielordner im Archiv, erscheint er dort automatisch unter „📷 Fotos“
mit einer Zeile pro Jahr und den Monaten.

## Installation und Bedienung

Siehe [LIESMICH.md](LIESMICH.md).

Bedient wird das Programm über eine **Oberfläche im Browser**, die nur auf deinem Rechner läuft.

- **Mac:** ZIP entpacken und `Installieren.command` mit Rechtsklick → Öffnen starten, danach `Exif auslesen.command`.
- **Windows:** ZIP entpacken und `Installieren (Windows).bat` doppelklicken, danach `Exif auslesen (Windows).bat`.
