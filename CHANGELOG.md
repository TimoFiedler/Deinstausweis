# Changelog

Alle bemerkenswerten Änderungen an diesem Projekt.
Format: [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach [SemVer](https://semver.org/lang/de/).

## [1.2.0] – 2026-12-07

### Geändert

- **Komplettes UI-Redesign** im modernen Business-Stil – die gesamte
  Geschäftslogik bleibt unverändert:
  - **Kopfbereich** mit Titel, Beschreibung und Statusanzeige (Bereit /
    Verarbeitung läuft / Erfolgreich abgeschlossen / Fehler aufgetreten).
  - **Karten-Layout** mit klaren Funktionsbereichen „01 · Profil & Layout“,
    „02 · Dateien & Speicherort“ und „Ergebnisse“ – weiße Karten mit
    abgerundeten Ecken auf dezentem Hellgrau (#F3F6FB).
  - **Hervorgehobener Generierungsbereich** „03 · AUSGABE ERSTELLEN“ in
    Marineblau (#172554) mit großer Aktionsschaltfläche „Ausweise generieren →“,
    modernem Fortschrittsbalken und Phasen-Beschreibungen
    (Excel einlesen → Fotos verarbeiten → Ausweise erstellen → abgeschlossen).
  - **Werkzeugleiste** „WEITERE WERKZEUGE“ mit Einstellungen und Self-Test.
  - **Ergebnis-Reiter**: Statusübersicht mit moderner Tabelle (große Zeilen,
    dezente Auswahlfarben, Zebrastreifen) und Protokoll als dunkle
    Entwicklerkonsole (#111827, Monospace, INFO/WARNING/ERROR farbig).
  - **Typografie**: Segoe UI, großzügige Abstände, einheitliche Größen,
    Mindestfenstergröße 960×760.
- Design-Palette der Oberfläche an die neuen Vorgaben angepasst (auch als
  Voreinstellung „Hell“); alle Farben bleiben in den Einstellungen
  einzeln änderbar.

## [1.1.0] – 2026-12-07

### Neu

- **Oberfläche konfigurierbar**: Farbschema der gesamten Anwendung mit den
  Voreinstellungen *Hell* und *Dunkel* sowie individuellen Farben (Hintergrund,
  Flächen, Akzent, Text, Eingabefelder) und Schriftgröße – alles in den
  Einstellungen (Reiter „Oberfläche“) änderbar, mit sofortiger Vorschau und
  automatischem Speichern; „Auf Standard zurücksetzen“ greift auch hier.
- **Menüleiste** (Datei, Bearbeiten, Extras, Hilfe) – Layout-Konfigurator,
  Einstellungen und Self-Test sind jetzt zusätzlich über das Menü erreichbar.
- **Layout-Konfigurator erweitert**: Kartenfarbe (Hintergrund) und Eck-Rundung
  der Karte sind jetzt direkt einstellbar; beim Wechsel zwischen Layouts
  springen alle Bedienelemente korrekt auf die Werte des gewählten Layouts.

### Geändert

- GENERIEREN-Schaltfläche nutzt den Akzentfarbton des Schemas.
- Self-Test um die Prüfung „UI-Einstellungen“ erweitert (jetzt 23 Prüfungen).

## [1.0.0] – 2026-12-07

### Neu

- **Profile & Layouts**: anlegen, duplizieren, löschen, importieren/exportieren;
  mehrere Layouts pro Profil, JSON-Speicherung neben der EXE (portabel).
- **Foto-Input**: JPG/JPEG/PNG/BMP/WEBP/TIFF/HEIC, tolerante Person-Zuordnung
  über den Dateinamen (Groß/Klein, Umlaute, ß/ss, Trennzeichen).
- **Automatischer Zuschnitt**: Gesichts-/Augenerkennung (Haar-Cascades),
  Neigungskorrektur, Augenhöhe exakt auf Layout-Position, Kopf zentriert;
  Fallback Mittelschnitt mit Status „prüfen“.
- **Ausweis-Erzeugung**: weiße Karte mit Vorder- und Rückseite; Name/Zugehörigkeit
  aus der Mitarbeiter.xlsx; zwei Rückseiten-Arten mit eigenem Blatt – **FLEX** (0/1)
  und **LÄNDERBAHN** (Abkürzungen); automatische Format-Erkennung, tolerante
  Spaltennamen.
- **Statusübersicht**: Foto vorhanden/fehlend, „prüfen“ (Augen nicht erkannt),
  Fotos ohne Excel-Eintrag; CSV-Export.
- **Layout-Konfigurator**: Live-Vorschau Vorder-/Rückseite, Elemente per Drag & Drop
  und mm/px-Eingabe, Elementtypen Text/Feld/Bild/Foto/Formen, alle Eigenschaften
  (Position, Größe, Abstände, Ausrichtung, Schrift, Farbe, Umbruch, Rundung,
  Rahmen, Sichtbarkeit), Kartengröße frei (Vorlage CR80), Foto-Fenster mit
  Augenhöhe/Kopfabstand.
- **Konfigurierbar**: alle Texte, Spaltenzuordnungen, 0/1→Tätigkeit,
  Abkürzung→Klartext, Ausgabeoptionen; Einstellungen werden automatisch
  gespeichert, „auf Standard zurücksetzen“ möglich.
- **Protokoll**: Zeitstempel, Stufen (Info/Warnung/Fehler), Anzeige in der
  Oberfläche, rotierende Logdatei neben der EXE, Export.
- **PDF-Ausgabe**: Front.pdf + Back.pdf mit identischer Reihenfolge/Seitenzahl,
  Seitenformat (A4/Karte/custom), Karten pro Seite, Ränder, Abstände,
  Schnittmarken, DPI, Dateinamen, Zielordner; optional Einzeldateien pro Person,
  kombiniertes PDF (vorne/hinten abwechselnd), Rückseite spiegeln/drehen für
  Duplexdruck (Kante lang/kurz).
- **Self-Test** (`--selftest` und Button): erzeugt Testdaten (alle Bildformate,
  beide Excel-Varianten, Beispielprofil) und prüft 22 Punkte der gesamten Kette;
  Ergebnisbericht mit bestanden/fehlgeschlagen.
- **Auslieferung**: eine all-in-one Windows-EXE (PyInstaller `--onefile`),
  ohne Installation und ohne Internet lauffähig; Build-Konfiguration und
  GitHub-Actions-Workflow mit Self-Test der fertigen EXE im Repository.
