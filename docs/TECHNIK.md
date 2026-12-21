# Technische Dokumentation – Dienstausweis-Generator

## 1. Projektstruktur

```
Deinstausweis/
├── README.md                     # Überblick, Schnellstart
├── CHANGELOG.md                  # Versionshistorie
├── requirements.txt              # Laufzeit-Abhängigkeiten (werden gebündelt)
├── requirements-build.txt        # PyInstaller
├── assets/                       # Wird IN die EXE gepackt
│   ├── cascades/                 # Haar-Cascades (Gesicht/Augen, OpenCV)
│   ├── fonts/                    # DejaVu-Schriften (Fallback/System)
│   ├── faces/                    # Testgesichter für den Self-Test
│   └── icon.ico                  # Anwendungssymbol
├── build/
│   ├── dienstausweis.spec        # PyInstaller-Konfiguration (onefile)
│   ├── entry.py                  # Einstiegspunkt der EXE
│   ├── make_icon.py              # Icon-Generator
│   └── export_examples.py        # erzeugt examples/
├── examples/                     # Beispiel-Profil, Beispiel-Mitarbeiter.xlsx
├── docs/                         # Handbuch, Technik, Bilder
├── src/dienstausweis/
│   ├── __init__.py               # Version
│   ├── __main__.py               # CLI: GUI, --selftest, --generate, --gui-smoke
│   ├── paths.py                  # portable Pfade (neben der EXE, Fallback)
│   ├── logging_setup.py          # rotierendes Logging, GUI-Queue-Handler
│   ├── models.py                 # Datenmodelle (Layout, Profil, Person, ...)
│   ├── settings.py               # globale Einstellungen (JSON, Autosave)
│   ├── profiles_io.py            # Profil/Layout-Speicherung, Standardlayout
│   ├── photo.py                  # Bildladen + Erkennung + Zuschnitt
│   ├── excel_parser.py           # Mitarbeiter.xlsx (FLEX/Länderbahn)
│   ├── matching.py               # Dateiname -> Person (tolerant)
│   ├── rendering.py              # Layout -> PIL-Bild (mm/px, Schriften)
│   ├── pdfout.py                 # Seitenraster, PDFs, Duplex, Einzeldateien
│   ├── status.py                 # Statuszeilen + CSV-Export
│   ├── pipeline.py               # Orchestrierung eines Laufs
│   ├── selftest.py               # Testdaten + 25 Prüfungen + Bericht
│   └── gui/
│       ├── common.py             # DnD, Farbwahl, Eingabefelder
│       ├── theme.py              # Farbschema der Oberfläche (hell/dunkel/frei)
│       ├── app.py                # Hauptfenster (mit Menüleiste)
│       ├── configurator.py       # Layout-Konfigurator
│       ├── guides.py             # Canva-Abstandshilfen (reine Rechenlogik)
│       └── dialogs.py            # Einstellungen, Self-Test
└── .github/workflows/build-windows.yml   # Windows-Build + Self-Test der EXE
```

## 2. Architektur

```
         ┌───────────────┐     ┌────────────────┐
         │ Mitarbeiter.  │     │ Foto-Ordner    │
         │ xlsx          │     │ (JPG..HEIC)    │
         └──────┬────────┘     └───────┬────────┘
                │ excel_parser         │ photo.load_image
                ▼                      ▼
           Person[]  ◄──── matching ─── Dateien
                │                      │
                │        photo.process_photo (Erkennung, Neigung, Zuschnitt)
                │                      │
                ▼                      ▼
        ┌─────────────────────────────────────┐
        │ pipeline.run_generation             │
        │  - Reihenfolge (name/excel/datei)   │
        │  - pro Person: Front + Back rendern │
        └──────────────┬──────────────────────┘
                       │ rendering.render_side (mm -> px, Schrift, Formen)
                       ▼
        ┌─────────────────────────────────────┐
        │ pdfout: Front.pdf / Back.pdf        │
        │  (Raster, Schnittmarken, Duplex)    │
        │  + Einzel-/Kombidateien + Status.csv│
        └─────────────────────────────────────┘
```

- **Kern-Module ohne GUI-Import** – `--selftest` und `--generate` laufen ohne
  tkinter (wichtig für CI und Headless-Betrieb).
- **GUI (tkinter)** importiert den Kern und läuft in Threads mit Queues
  (Fortschritt/Log bleiben flüssig). Das UI-Redesign (Version 1.2) nutzt ein
  Karten-Layout (`gui/common.py: Card`, `StatusPill`) und die Design-Tokens in
  `gui/theme.py` (Segoe UI, Marineblau/Akzentblau, heller Hintergrund).
- **Alle Werte sind konfigurierbar**: Layouts/Profile als JSON, Spaltennamen,
  0/1- und Abkürzungs-Mappings, die **Berechtigungs-Zuordnung** (Spalte →
  Berechtigung, gesetzt/nicht-gesetzt-Werte), Ausgabeoptionen und UI-Farben in
  `settings.json`.

## 3. Datenspeicher (portabel, neben der EXE)

```
data/
├── settings.json          # globale Einstellungen
├── profiles/
│   └── profile-xxxx.json  # Profile inkl. aller Layouts
├── logs/
│   └── dienstausweis.log  # rotierend (2 MB, 5 Sicherungen)
├── output/                # Standard-Ausgabeordner
└── _selftest/             # Testdaten des Self-Tests
```

Ist das EXE-Verzeichnis nicht beschreibbar (z. B. `Programme`), weicht die
Anwendung automatisch auf `%LOCALAPPDATA%\Dienstausweis-Generator` aus.

## 4. Konfigurationsformate (JSON-Schema mit Beispielen)

### 4.1 settings.json (Auszug)

```json
{
  "version": 1,
  "log_level": "INFO",
  "last_profile_id": "profile-1a2b3c",
  "last_input_dir": "C:/Bilder",
  "last_excel_path": "C:/Daten/Mitarbeiter.xlsx",
  "last_output_dir": "C:/Ausgabe",
  "scan_recursive": true,
  "photo_formats": [".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff", ".heic", ".heif"],
  "matching_threshold": 0.62,
  "sort_order": "name",
  "column_synonyms": {
    "nachname": ["nachname", "name", "familienname"],
    "vorname": ["vorname", "firstname"],
    "zugehoerigkeit": ["zugehoerigkeit", "bereich", "abteilung"],
    "personalnummer": ["personalnummer", "persnr", "id"]
  },
  "output": {
    "front_filename": "Front.pdf",
    "back_filename": "Back.pdf",
    "page_format": "A4",
    "cards_per_row": 0,
    "cards_per_col": 0,
    "margin_mm": 10.0,
    "gap_mm": 5.0,
    "crop_marks": true,
    "dpi": 300,
    "mirror_back": "none",
    "single_files": false,
    "combined_pdf": false,
    "auto_status_csv": true
  },
  "ui": {
    "preset": "hell",
    "font_size": 10,
    "font_family": "Segoe UI",
    "background": "#F3F6FB",
    "surface": "#FFFFFF",
    "border": "#E2E8F0",
    "primary": "#172554",
    "accent": "#2563EB",
    "text": "#1E293B",
    "muted": "#64748B",
    "entry_background": "#FFFFFF",
    "console_bg": "#111827",
    "console_fg": "#E5E7EB",
    "success": "#16A34A",
    "danger": "#DC2626",
    "on_primary": "#FFFFFF"
  }
}
```

### 4.2 Profil mit Layout (Auszug)

```json
{
  "id": "profile-1a2b3c",
  "name": "Beispielprofil",
  "active_layout_id": "layout-9f8e7d",
  "layouts": [
    {
      "id": "layout-9f8e7d",
      "name": "Standard CR80",
      "card": { "width_mm": 85.6, "height_mm": 53.98,
                "background": "#ffffff", "corner_radius_mm": 3.18 },
      "photo_window": { "eye_height_ratio": 0.42,
                        "head_margin_mm": 3.0,
                        "face_fill_ratio": 0.70 },
      "back_format": "auto",
      "front": {
        "elements": [
          { "id": "el-1", "type": "photo", "x_mm": 6, "y_mm": 14,
            "w_mm": 27, "h_mm": 36, "border_color": "#808080",
            "border_width_mm": 0.3, "visible": true },
          { "id": "el-2", "type": "field", "field": "name",
            "x_mm": 36, "y_mm": 16, "w_mm": 43, "h_mm": 8,
            "font_family": "DejaVu Sans", "font_size_pt": 13.0,
            "bold": true, "color": "#000000", "align": "left",
            "valign": "top", "wrap": true, "line_spacing": 1.15,
            "padding_mm": 0.5 }
        ]
      },
      "back": { "elements": [ ] }
    }
  ]
}
```

**Elementtypen**: `text`, `field`, `image`, `logo`, `photo`, `kreuz`, `rect`,
`ellipse`, `line`. `kreuz` zeigt ein Berechtigungs-Kästchen, dessen Marke
(X/Haken/Punkt) aus Personendaten (`extras.<Spalte>`, `flex_items`-Mitgliedschaft)
oder statisch (`extra.checked`) folgt. Die **Berechtigungs-Zuordnung**
(`settings.berechtigungen`, Seite „Berechtigungen“ im Seitenmenü der
Einstellungen) wird beim Einlesen per
`wende_berechtigungen_an` ausgewertet: der boolesche Wert landet unter dem
Berechtigungsnamen in `Person.berechtigungen`; `flex_items` und `extras.<Name>`
werden als Kompatibilitätsspiegel für bestehende Layouts aktualisiert. Die
Entscheidung „gesetzt“ trifft zentral `wert_ist_gesetzt` (Vorrang:
nicht-gesetzt-Liste, dann gesetzt-Liste, sonst Standard 1/wahr/x/ja …) –
dieselbe Funktion wertet die **Excel-Live-Vorschau** der Einstellungs-Seite aus
(`lese_vorschau`, `spalte_index`, `spaltenwerte` in `excel_parser.py`), sodass
Vorschau und Ausgabe immer übereinstimmen. Neue Kreuz-Elemente im Konfigurator
verwenden die Auswahlliste aus Einstellungen → Berechtigungen und speichern
die direkte Bindung `field=berechtigungen.<Name>`; „statisch“ bleibt als
Alternative verfügbar. Bestehende `flex_items`-/`kuerzel`-Listen- und
`extras.<Spalte>`-Bindungen sowie ältere direkte Felder werden beim Öffnen
zugeordnet oder als kompatible Optionen erhalten. `rendering._kreuz_gesetzt`
prüft zuerst den expliziten booleschen Wert und fällt bei fehlender Zuordnung
auf Listen-/Extras-Werte zurück. Die Kreuz-Schlüssel-Suche ist tolerant
(Groß/Klein, Leerzeichen, Umlaute – „Führraum“ ≡ „Fuehrraum“).
Im Layout-Editor helfen beim Verschieben **Abstandshilfen**
(`gui/guides.py`): vorhandene Abstände zwischen Nachbarelementen dienen als
Referenz – Positionen auf diesen Abständen rasten ein und werden als
Hilfslinien mit Wert angezeigt. Zeilenumbruch-Prinzip: Texte werden
umgebrochen, aber nie verkleinert; braucht ein Element mehr Höhe als seine
Box, rückt alles darunter nach unten (Fluss-Prinzip, Zeile = gleiche
y-Position, gemeinsamer Versatz).
**Felder**: `name`, `nachname`, `vorname`, `zugehoerigkeit`, `personalnummer`,
`flex_items` (1-Tätigkeiten, mehrzeilig), `kuerzel`, `kuerzel_klartext`,
`berechtigungen.<Name>` (boolesches Berechtigungsfeld) und `extras.<Spaltenname>`.

## 5. Foto-Pipeline (photo.py)

1. Laden (Pillow + pillow-heif für HEIC), EXIF-Rotation.
2. Erkennung auf ggf. verkleinertem Bild: Haar-Cascade `frontalface_default`
   (Fallback `alt2`), größtes Gesicht gewinnt.
3. Augen im oberen Gesichtsbereich: `eye_tree_eyeglasses` (Fallback `eye`);
   bestes Augenpaar (waagerecht, getrennt).
4. Neigungskorrektur: Winkel der Augenlinie, Affin-Rotation.
5. Zuschnitt mit den Regeln (Maximum der Kandidaten):
   - Gesichtshöhe = `face_fill_ratio` × Foto-Höhe,
   - Kopfabstand ≥ `head_margin_mm`,
   - Kinn bleibt sichtbar,
   - **Augenlinie exakt auf `eye_height_ratio`**, Kopf horizontal zentriert.
   - Außerhalb des Bildes liegende Bereiche werden weiß aufgefüllt (Format bleibt exakt).
6. Ohne Augen (aber Gesicht): Augenhöhe geschätzt (40 % der Gesichtshöhe),
   Status `pruefen`. Ohne Gesicht: Mittelschnitt, Status `pruefen`.

## 6. Build-Anleitung (Windows-EXE)

```powershell
pip install -r requirements.txt -r requirements-build.txt
pyinstaller --noconfirm build/dienstausweis.spec
# Ergebnis: dist\Dienstausweis-Generator.exe
```

Die Spec-Datei bündelt: Python-Runtime, Bibliotheken (OpenCV inkl.
Erkennungsmodelle, Pillow, openpyxl, numpy, tkinterdnd2), `assets/`
(Cascades, Schriften, Testgesichter, Icon). Ergebnis ist **eine** EXE
(`--onefile`), die ohne Installation und ohne Internet läuft.

Hinweise:

- `console=True` in der Spec – damit ist die Self-Test-Ausgabe sichtbar; im
  GUI-Modus wird das Konsolenfenster automatisch versteckt.
- Die EXE wird als **Release-Asset** veröffentlicht und **nicht** eingecheckt
  (siehe `.gitignore`).

### GitHub-Actions-Workflow

`.github/workflows/build-windows.yml` baut auf `windows-latest`:

1. Self-Test im Quelltext,
2. PyInstaller-Build,
3. **Self-Test der fertigen EXE** (`Dienstausweis-Generator.exe --selftest`),
4. **GUI-Smoke der fertigen EXE** (`--gui-smoke`, erzeugt zusätzlich einen Screenshot),
5. Artefakt-Upload; bei Tag `v*` automatisch ein Release mit der EXE.

## 7. Self-Test

`python -m dienstausweis --selftest` bzw. `Dienstausweis-Generator.exe --selftest`

Erzeugte Testdaten (`data/_selftest`):

- 8 Personen, 8 Fotos in **allen** Formaten (JPG/PNG/BMP/WEBP/TIFF/HEIC) +
  ein Foto ohne Excel-Eintrag und ein Foto ohne Gesicht,
- `Mitarbeiter.xlsx` mit den Blättern **FLEX** (0/1) und **Länderbahn**
  (Abkürzungen),
- Beispiel-Profil.

25 Prüfungen (Auswahl): Bildformate laden, Gesichts-/Augenerkennung,
Zuschnitt (Augenhöhe exakt), Fallback, Excel-Parsing beider Formate,
Spaltentoleranz, tolerant Matching, Layout-Roundtrip (Konfigurator),
Einstellungen (Autosave/Reset), UI-Einstellungen (Farbschema/Schriftgröße),
Rendering Vorder/Rückseite, Statusliste,
CSV-Export, Front.pdf/Back.pdf (gleiche Seitenzahl + Reihenfolge),
Einzel-/Kombi-PDF, Duplex-Option, Logging.

Ergebnis: Bericht auf der Konsole + `data/selftest_report.txt`;
Exit-Code ≠ 0, wenn ein Test fehlschlägt (damit der CI-Build bricht).

## 8. Abhängigkeiten

| Bibliothek | Zweck |
|---|---|
| opencv-python-headless (4.x) | Gesichts-/Augenerkennung (Haar-Cascades) |
| Pillow | Bildverarbeitung, Rendering, PDF |
| pillow-heif | HEIC/HEIF |
| openpyxl | lesen/schreiben der Mitarbeiter.xlsx |
| numpy | Bildumwandlungen für OpenCV |
| tkinterdnd2 | Drag & Drop in der Oberfläche (optional) |

Die Haar-Cascades liegen als eigene Dateien in `assets/cascades` und werden
aus dem Bündel geladen (unabhängig von `cv2.data`).

## 9. Tests, CI und Qualitätstechnik

- **pytest-Suite** (`tests/`, 231 Tests): Parser, Matching, Foto-Pipeline,
  Rendering (Golden Images mit Pixel-Toleranz), PDF, Status/CSV, Logging,
  Einstellungen, Profile, Robustheit (defekte Dateien), Abbruch, DPI,
  Theme, Vorschau-Korrektur. `python -m pytest tests/`
- **Ruff** (Stil/echte Fehler) und **Mypy** (Typen des Kerns) laufen
  fehlerfrei: `ruff check src tests` / `mypy`.
- **CI** (`.github/workflows/ci.yml`): pytest + Self-Test auf **Linux und
  Windows**, Abdeckungsbericht als Artefakt, Ruff/Mypy als Lint-Job.
- **Build-Workflow** (`build-windows.yml`): Quell-Selftest → PyInstaller →
  EXE-Selftest → GUI-Smoke (`--gui-smoke`, öffnet alle Fenster auch im
  Dunkelmodus) → Screenshots (hell + dunkel) → Release bei Tags.
- **Datenschutz**: Logs enthalten keine Namen/Dateipfade (Tests sichern
  das ab); Beispieldaten sind durchweg erfunden.
- **Multiprocessing**: die Foto-Verarbeitung läuft in einem Prozess-Pool
  (spawn, wie unter Windows); `multiprocessing.freeze_support()` in
  `build/entry.py` macht das Bündel damit kompatibel. Der Pool fällt
  automatisch auf serielle Verarbeitung zurück, falls Prozesse nicht
  möglich sind.
- **Benchmark**: `build/bench_pipeline.py` erzeugt N Testpersonen und misst
  seriell gegen parallel (Vorher/Nachher-Zeiten).

## 10. Bekannte Grenzen

- Echtes Windows-Rendering (Schriftschnitte, DPI 150 %) kann nur auf einem
  echten Windows-Rechner final beurteilt werden – die Build-CI prüft den
  GUI-Smoke unter Windows, ersetzt aber keinen Sichttest auf Win 10/11.
- Die parallele Verarbeitung bringt auf 2-Kern-Systemen nur wenig (die
  Gesichtserkennung nutzt dort die wenigen Kerne intern bereits); auf
  Mehrkern-PCs sinkt die Laufzeit deutlich.
