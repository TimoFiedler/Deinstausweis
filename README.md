# Dienstausweis-Generator

Der **Dienstausweis-Generator** erzeugt aus einem Ordner mit Passbildern und einer
`Mitarbeiter.xlsx` vollständige Dienstausweise (Vorder- **und** Rückseite) als
druckfertige PDF-Dateien. Die Anwendung ist als **eine einzige Windows-EXE**
ausgeliefert: keine Installation, keine Internetverbindung, alles inklusive
(Runtime, Bibliotheken, Erkennungsmodelle, Schriften, Standard-Layouts).

![Oberfläche](docs/images/gui.png)

![Vorderseite](docs/images/karte_vorderseite.png)
![Rückseite FLEX](docs/images/karte_rueckseite_flex.png)
![Rückseite Länderbahn](docs/images/karte_rueckseite_laenderbahn.png)
![PDF-Seite mit Schnittmarken](docs/images/pdf_seite.png)

## Funktionen

- **Profile & Layouts** – mehrere Profile anlegen, duplizieren, importieren/exportieren;
  jedes Profil kann mehrere eigene Layouts (Vorder-/Rückseite) enthalten. Alles als JSON
  neben der EXE (portabel).
- **Foto-Input** – JPG, JPEG, PNG, BMP, WEBP, TIFF und **HEIC**; der Dateiname ordnet das
  Foto tolerant der Person zu (`Nachname_Vorname`, `Vorname Nachname`, Umlaute, ß/ss,
  Groß/Kleinschreibung, beliebige Trennzeichen).
- **Automatischer Zuschnitt** – Gesichts- und Augenerkennung, Neigungskorrektur; die Augen
  liegen exakt auf der im Layout definierten Höhe, der Kopf ist zentriert, das
  Seitenverhältnis einheitlich. Fallback: sauberer Mittelschnitt und Status „prüfen“.
- **Vorschau & Nachkorrektur** – Klick auf eine Statuszeile zeigt Foto, Zuschnitt und
  Karte; der Zuschnitt kann manuell verschoben/vergrößert und gespeichert werden.
- **Ausweis bauen** – weißer Dienstausweis mit Foto, Name und Zugehörigkeit aus der
  Mitarbeiter.xlsx. Zwei Rückseiten-Arten mit eigenem Blatt: **FLEX** (0/1-Spalten) und
  **LÄNDERBAHN** (Abkürzungen). Der Parser erkennt das Format automatisch und ist tolerant
  bei Spaltennamen.
- **Statusübersicht** – wer hat ein Foto, wer keins, wo ist „prüfen“ nötig, welche Fotos
  haben keinen Excel-Eintrag. Export als CSV. Laufende Durchläufe lassen sich abbrechen,
  die Restzeit wird angezeigt.
- **Layout-Konfigurator** – grafisch mit Live-Vorschau; Elemente per Drag & Drop und
  exakt per mm/px-Eingabe; beim Verschieben **Canva-Abstandshilfen**: auf vorhandene
  Abstände einrasten (z. B. 1 mm) und Abstände als Hilfslinien mit Wert anzeigen;
  pro Element Position, Größe, Abstände, Ausrichtung,
  Schriftart/-größe/-farbe, Zeilenumbruch, Rundung, Rahmen, Sichtbarkeit. Das
  Eigenschaftenpanel ist per Mausrad und Scrollleiste bedienbar.
- **Eigenes Logo je Profil** – z. B. VLEXX-Logo im Profil „Vlexx“, LÄNDERBAHN-Logo im
  Profil „Länderbahn“. Verwaltet unter **Einstellungen → Logo** (Vorschau, Auswählen,
  Entfernen), angezeigt über das Layout-Element „Logo (Profil)“ oder ein Bild-Element
  mit der Quelle „Profil-Logo“.
- **Berechtigungs-Kreuze** – das Layout-Element „Kreuz (Berechtigung)“ zeigt auf der
  Rückseite ein Kästchen, das je Person passend zu ihren Berechtigungen gesetzt ist.
  Über **Einstellungen → „Berechtigungen“** legen Sie als Zuordnungstabelle fest, aus
  welcher Excel-Spalte jede Berechtigung gelesen wird und welche Zellwerte gesetzt/
  nicht gesetzt bedeuten – mit **Excel-Live-Vorschau**: Spalten und Werte direkt an
  den echten Daten auswählen und sofort sehen, wer welche Berechtigung hat.
  Welches Kästchen zu welcher Berechtigung gehört, stellen Sie im
  **Layout-Konfigurator** per Auswahlliste ein. Die Zuordnung wird als expliziter
  boolescher Wert pro Person gespeichert; bestehende Listen-, Excel-Spalten- und
  direkte Bindungen bleiben aus Kompatibilitätsgründen lesbar. Marke
  (Kreuz/Haken/Punkt) frei wählbar.
- **Konfigurierbare Oberfläche** – Farbschema (Hell/Dunkel/automatisch nach
  Windows-Einstellung/individuelle Farben für Hintergrund, Akzent, Text, Eingabefelder)
  und Schriftgröße, mit sofortiger Vorschau. Das Fenster merkt sich Größe und Position.
- **Alles konfigurierbar** – Texte, Spaltenzuordnungen, Berechtigungs-Zuordnung
  (Spalte → Name, eigene Wertelisten), Ausgabeoptionen. Die Einstellungen haben
  ein übersichtliches **Seitenmenü** (Allgemein, Logo, Spaltenzuordnung,
  Berechtigungen, Ausgabe, Log); alles wird automatisch gespeichert, „auf Standard
  zurücksetzen“ ist jederzeit möglich.
- **Protokoll** – Zeitstempel und Stufen (Info/Warnung/Fehler), in der Oberfläche sichtbar
  und als rotierende Logdatei neben der EXE; exportierbar.
- **Konfigurierbare PDF-Ausgabe** – `Front.pdf` und `Back.pdf` mit identischer
  Reihenfolge (für Duplexdruck), Seitenformat, Karten pro Seite, Ränder, Abstände,
  Schnittmarken, DPI, Dateinamen, Zielordner. Optional Einzeldateien pro Person und ein
  kombiniertes PDF (vorne/hinten abwechselnd), Rückseite spiegeln/drehen für
  Duplexdruck (Kante lang/kurz).
- **Self-Test** (`--selftest` oder Button) – erzeugt Testdaten und prüft die gesamte Kette
  inklusive PDF-Seitenzahl, Reihenfolge und Logging.

## Schnellstart

1. `Dienstausweis-Generator.exe` doppelklicken (keine Installation nötig).
2. **Profil** wählen (Standard-Profil ist beim ersten Start vorhanden).
3. **Foto-Ordner** wählen – oder den Ordner einfach ins Feld ziehen.
4. **Mitarbeiter.xlsx** wählen – oder die Datei ins Feld ziehen.
5. **GENERIEREN** klicken.

Fertig: Im Ausgabe-Ordner liegen `Front.pdf`, `Back.pdf` und `Status.csv`.
Vorder- und Rückseiten-PDF haben dieselbe Reihenfolge und Seitenzahl – ideal für
den Duplexdruck (beide PDFs auf dasselbe Papier blattweise).

## Systemvoraussetzungen

- Windows 10/11 (64 Bit). Die EXE ist eigenständig – es wird **kein** Python benötigt.
- Für den Druck ein PDF-fähiges Programm (z. B. Acrobat Reader, Browser).
- Optional: Microsoft Excel oder ein anderes Programm, um `.xlsx` zu bearbeiten.

## Dokumentation

- [Benutzerhandbuch](docs/BENUTZERHANDBUCH.md) – Profile, Layout-Konfigurator,
  Mitarbeiter.xlsx-Formate, Fotoanforderungen, PDF-Ausgabe, Status und Log.
- [Technische Dokumentation](docs/TECHNIK.md) – Projektstruktur, Architektur,
  JSON-Schema, Build-Anleitung, Self-Test.
- [Troubleshooting](docs/TROUBLESHOOTING.md) – SmartScreen/Defender,
  Schreibrechte, Fotozuordnung, Laufzeitfehler.
- [Release-Check](docs/RELEASE_CHECK.md) – Prüfbericht der Vollversion
  (Befund → Fix → Verifikation, offene Punkte, manuelle Testliste).
- [CHANGELOG.md](CHANGELOG.md) – Änderungen pro Version.

## Repository-Inhalt

| Ordner/Datei | Inhalt |
|---|---|
| `src/dienstausweis/` | kompletter Quellcode (Module + GUI) |
| `assets/` | Haar-Cascades (Gesichts-/Augenerkennung), Schriften, Testgesichter, Icon |
| `examples/` | Beispiel-Profil und Beispiel-`Mitarbeiter.xlsx` (FLEX + Länderbahn) |
| `build/` | PyInstaller-Spec, Icon-Generator, Beispiel-Export, Benchmark |
| `.github/workflows/` | CI (Tests Linux+Windows, Lint) und Windows-Build mit EXE-Self-Test |
| `docs/` | Handbuch, Technik, Bilder |

## Build (für Entwickler)

```bash
pip install -r requirements.txt -r requirements-build.txt
pyinstaller --noconfirm build/dienstausweis.spec
```

Die fertige EXE liegt dann in `dist/Dienstausweis-Generator.exe`. Der Build läuft
auch automatisch in der GitHub-Actions-Workflow „Build Windows EXE“; dort wird die
EXE vor der Auslieferung mit `--selftest` und `--gui-smoke` geprüft. Die EXE wird
**nicht** in den Quellcode eingecheckt, sondern als **Release-Asset** veröffentlicht.

### Tests und Qualität

```bash
pip install -r requirements-dev.txt
python -m pytest tests/          # automatische Regressionstests (inkl. Golden Images)
ruff check src tests             # Stil und echte Fehler
mypy                             # Typenprüfung des Kerns
python -m dienstausweis --selftest   # Funktionstests mit Testdaten
```

Der CI-Workflow prüft Tests und Self-Test auf **Linux und Windows**;
`build/bench_pipeline.py` misst die Laufzeit der Foto-Pipeline.

## Lizenz / Hinweise

- Haar-Cascades: OpenCV (Apache-2.0), aus `opencv` übernommen.
- DejaVu-Schriften: Bitstream Vera / DejaVu-Lizenz (frei weitergebbar).
- Testgesichter: KI-erzeugte Beispielbilder für den Self-Test.
