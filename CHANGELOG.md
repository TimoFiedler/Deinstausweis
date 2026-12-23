# Changelog

Alle bemerkenswerten Änderungen an diesem Projekt.
Format: [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach [SemVer](https://semver.org/lang/de/).

## [Unreleased]

## [1.10.1] – 2026-12-21

### Behoben
- **Layout-Eigenschaften scrollbar**: Das rechte Eigenschaftenpanel lässt sich
  per Mausrad und Scrollleiste bedienen.
- **Berechtigungen zuverlässig übernehmen und speichern**: Änderungen an
  Berechtigungszuordnungen werden sofort gespeichert; aktuelle
  Layout-Eigenschaften werden vor dem Profilspeichern nochmals übernommen.
  Die Berechtigungswerte werden explizit pro Person gespeichert und bleiben
  zusätzlich für ältere Layouts kompatibel.

## [1.13.0] – 2026-12-23

### Neu
- **Berechtigungsliste auf der Rückseite**: Neues Element „Berechtigungsliste“ (Feld
  `berechtigungen_liste`). Es zeigt nur die **zutreffenden** Berechtigungen, **lückenlos
  untereinander von oben** – nicht zutreffende entfallen, die übrigen rücken nach.
  Trifft nichts zu, bleibt das Element leer.
- Pro Berechtigung lässt sich in den Einstellungen ein **„Text auf Karte“** hinterlegen
  (z. B. „Eisenbahnbediensteter gem. § 64a EBO“); ohne Angabe gilt der Name.
  Die Reihenfolge entspricht der Zuordnungstabelle.

## [1.12.0] – 2026-12-21

### Geändert
- **Layout-Editor im Canva-Stil**: Palette „Hinzufügen“ mit Symbolen, Ebenenliste mit
  lesbaren Namen (oben = vorne), scharfe und größere Vorschau mit Schatten,
  Auswahlrahmen mit **Anfassern zum Skalieren**, schwebende Mini-Leiste
  (Duplizieren, Ebene, Löschen), Hover-Hervorhebung, Doppelklick zum Bearbeiten,
  Seitenumschalter Vorder-/Rückseite, „Auf Karte ausrichten“.
- **Tastatur**: Pfeiltasten (1 mm, mit Umschalt 5 mm), Entf, Strg+D, Esc.
- Neue Elemente erscheinen mittig auf der Karte; der Button „Werte übernehmen“ entfällt
  (Änderungen gelten sofort).
- Abstandshilfen zeigen nur noch die nächstliegenden Abstände als kompakte Markierung.

### Behoben
- Verschieben mit aktivem Raster blieb bei kleinen Mausbewegungen hängen.

## [1.11.1] – 2026-12-21

### Behoben
- **Mehrere gleichnamige Spalten („ja“) in der Berechtigungs-Zuordnung**: Jede Spalte
  lässt sich jetzt einzeln zuordnen. Gleichnamige Spalten werden durchnummeriert
  (`ja`, `ja (2)`, `ja (3)` …); bisher traf jede Zuordnung die erste „ja“-Spalte,
  beim Einlesen zählte dagegen die letzte.
- **Spalte per Klick wählen**: In der Excel-Live-Vorschau (Einstellungen → Berechtigungen)
  genügt ein Klick auf die Spalte, um sie der gewählten Berechtigung zuzuordnen; die
  gewählte Spalte ist mit ▶ markiert.

## [1.11.0] – 2026-12-21

### Behoben
- **Einstellungen frieren ein oder stürzen ab**: Excel-Dateien mit nur formatierten,
  leeren Zellen (z. B. bis XFD1048576) blockierten den Dialog minutenlang. Excel wird
  jetzt begrenzt gelesen, die Vorschau erst bei Bedarf und im Hintergrund geladen
  (mit Lade- und Fehlerzustand). Beschädigte `settings.json`-Werte fallen auf den
  Standard zurück statt den Dialog abzubrechen.
- „Auf Standard zurücksetzen“ schrieb die alten Werte beim Schließen wieder zurück.
- Unerwartete Fehler in der Oberfläche werden angezeigt und protokolliert; der
  GUI-Smoke schlägt bei ihnen fehl.
- **Fenster**: Dialoge öffnen modal, nur einmal, mittig und im Vordergrund; gespeicherte
  Fensterpositionen außerhalb des Bildschirms (z. B. getrennter Monitor, minimiert)
  werden verworfen; negative Positionen werden richtig gespeichert.
- Konfigurator: Layout-Wechsel und Rückgängig übernahmen Foto-Werte des vorherigen
  Zustands; ein dupliziertes Layout erhielt keine ID (falsches Layout aktiv); ein
  dupliziertes Element verlor beim Speichern seinen Versatz; Werte wurden beim
  Speichern gerundet (53,98 → 54,0); das Hauptfenster aktualisierte seine Layout-Liste nicht.
- Mausrad scrollt nur das Element unter dem Zeiger (nicht mehr das Hauptfenster).
- **Zugriffsrechte**: Ausgabeordner und gesperrte Zieldateien (PDF noch geöffnet)
  werden vor dem Lauf geprüft; Zugriffsfehler erscheinen als verständliche Meldung.
- Fehlt die einer Berechtigung zugeordnete Excel-Spalte oder verweist ein Kreuz auf eine
  nicht mehr vorhandene Berechtigung, erscheint eine Warnung statt leerer Kreuze.
- CI-Prüfungen laufen mit minimalen Rechten (`contents: read`).

### Geändert
- **Kompakteres Layout** mit zentralen Abstands-Tokens (`theme.SPACE`/`PAD`); der
  Konfigurator passt bei 1240 px Breite vollständig ins Fenster (vorher 1931 px nötig).
- Konfigurator: Karteneinstellungen auf eigenem Reiter, nur zum Elementtyp passende
  Eigenschaften, Verwalten-Menü für Layouts, „Element hinzufügen“ als Menü.
- Einstellungen: scrollbare Seiten, untere Leiste immer sichtbar, Berechtigungen
  untereinander statt nebeneinander.
- Hauptfenster: ein Titel, ein Status, Profilaktionen im Menü „Profil verwalten“,
  Abbrechen nur während eines Laufs sichtbar.

## [1.10.0] – 2026-12-21

### Neu
- **Kreuz-Zuordnung direkt im Layout-Konfigurator**: Das Eigenschaftsfeld
  „Berechtigung“ ist jetzt eine **Auswahlliste mit den Namen aus Einstellungen
  → „Berechtigungen“** – ein Klick genügt, kein Freitext-Tippen mehr. Eine
  Statuszeile zeigt sofort, ob das Kästchen zu einer Berechtigung der Tabelle
  passt (grün) oder leer bleiben würde (rot).
- **Neue Kästchen sind sofort einsatzbereit**: Beim Anlegen eines Kreuz-
  Elements werden das Feld automatisch auf „flex_items“ gesetzt und der
  Schlüssel vorbelegt (Text rechts daneben bzw. der nächste noch nicht
  belegte Tabellenname).

### Behoben
- **„Berechtigungen werden ausgelesen, aber es erscheinen keine Kreuze“**:
  Ursache war die Kopplung – der Freitext-Schlüssel des Kästchens musste dem
  Tabellennamen exakt entsprechen, und neu angelegte Kästchen hatten gar kein
  Feld gesetzt (statisch, daher nie gesetzt). Beides ist behoben: Auswahl aus
  der Tabelle + automatische Feld-Kopplung.

## [1.9.0] – 2026-12-14

### Neu
- **Excel-Live-Vorschau** auf der Seite „Berechtigungen“: Die echte
  Mitarbeiter.xlsx wird direkt angezeigt (Datei/Blatt wählen). Spalte und
  Zellwerte ordnen Sie per Klick zu („als gesetzt“, „als nicht gesetzt“,
  „Standard“) – und die Spalte „✓“ zeigt **sofort, wer welche Berechtigung
  hat**, bevor die Ausweise erzeugt werden.

### Behoben
- **Kreuz-Schlüssel sind jetzt tolerant**: Groß/Kleinschreibung, Leerzeichen
  und Umlaut-Schreibweisen („Führraum“ ≡ „Fuehrraum“) werden beim Zuordnen
  der Kästchen berücksichtigt.
- Ursachenhilfe „keine Hacken auf der Rückseite“: Wenn die Rückseite nur
  Texte ohne Kästchen zeigt, enthält das **Layout keine Kreuz-Elemente** –
  das Handbuch erklärt jetzt das Nachlegen (Hinzufügen → Kreuz) und eine
  korrigierte Beispieldatei (`Vlexx1.json`) liegt bereit.

### Geändert
- Die „gesetzt“-Semantik liegt zentral in `wert_ist_gesetzt` – Parser und
  Live-Vorschau werten Werte immer identisch aus.

## [1.8.0] – 2026-12-14

### Geändert
- **Einstellungen überarbeitet**: Statt Reiter gibt es jetzt ein übersichtliches
  **Seitenmenü links** (Allgemein, Logo, Spaltenzuordnung, Berechtigungen,
  Ausgabe, Log) mit Seitenüberschriften und Abschnitten; der aktive Eintrag ist
  hervorgehoben. „Oberfläche“ ist jetzt ein Abschnitt von „Allgemein“.
  Der GUI-Smoke der Build-CI läuft alle Seiten durch.

### Entfernt
- **Reiter „FLEX 0/1“ und „Abkürzungen“ – inklusive Funktion** (wie gewünscht):
  Das Umbenennen von 0/1-Spalten und die Auflösung von Abkürzungen in Klartext
  entfallen. Für benannte Berechtigungen/Tätigkeiten ist die Seite
  „Berechtigungen“ der vorgesehene Weg (Name = Anzeigetext, Spalte =
  Excel-Spalte, eigene Wertelisten). Alte Einträge (`flex_labels`,
  `abbr_labels`, `resolve_abbreviations`) in der `settings.json` werden beim
  Einlesen entfernt und ignoriert. Das Feld `kuerzel_klartext` bleibt für alte
  Layouts erhalten und zeigt die Abkürzungen selbst.

## [1.7.0] – 2026-12-14

### Neu
- **Berechtigungen korrekt aus der Excel gelesen**: Die Wertemenge für
  „gesetzt“ wurde erweitert (u. a. `yes`, `on`, `✓`, `gekreuzt`, `gesetzt`) –
  vorher wurden Werte wie „yes“ fälschlich als *nicht gesetzt* gelesen und
  lieferten falsche Kreuze.
- **Neuer Einstellungs-Reiter „Berechtigungen“**: Zuordnungstabelle – pro
  Berechtigung legen Sie fest, aus welcher **Excel-Spalte** sie gelesen wird
  und welche Zellwerte **gesetzt** bzw. **nicht gesetzt** bedeuten
  (kommagetrennte Wertelisten, „nicht gesetzt“ hat Vorrang). Die Spalten der
  zuletzt gewählten Mitarbeiter.xlsx werden direkt angeboten. Die Namen der
  Zuordnung erscheinen wie bisher in `flex_items` – die Kreuz-Elemente
  (Schlüssel) funktionieren damit ohne Umwege.
- **Canva-Abstandshilfen im Layout-Editor**: Beim Verschieben rastet ein
  Element auf die **im Layout vorhandenen Abstände** ein (z. B. wenn zwei
  Dinge 1 mm auseinanderstehen, wird auf 1 mm eingerastet) und die Abstände
  werden als **Hilfslinien mit Wert** („1 mm“) angezeigt. Das 1-mm-Raster
  bleibt als Fallback aktiv.

### Dokumentation
- Handbuch: Kapitel „Berechtigungen“ überarbeitet (Zuordnungstabelle),
  Konfigurator-Kapitel um die Abstandshilfen ergänzt.
- Änderungslog: Veröffentlichungsdatum von 1.6.1 korrigiert (2026-12-14).

## [1.6.1] – 2026-12-14

### Geändert
- **Zeilenumbruch nach Vorgabe überarbeitet**: Der Text wird umgebrochen,
  aber **nicht mehr verkleinert** – die Schriftgröße bleibt erhalten.
  Braucht ein umgebrochener Text mehr Platz als sein Element, **rückt alles
  darunter nach unten** (Fluss-Prinzip; pro Zeile zählt der größte Bedarf
  einmal). Lange Einzelwörter werden hart umgebrochen.

## [1.6.0] – 2026-12-07

### Neu
- **Berechtigungs-Kreuze (Rückseite)**: neues Layout-Element **„Kreuz
  (Berechtigung)“** – ein Kästchen, das je Person passend zu ihren
  Berechtigungen gesetzt erscheint (Marke: **Kreuz**/Haken/Punkt). Binding:
  `extras.<Spaltenname>` (0/1-Spalte: gesetzt bei 1/wahr/x/ja) oder
  `flex_items`/`kuerzel`-Mitgliedschaft per **Schlüssel**; statisch über
  „Standard gesetzt“. Rahmen/Füllfarbe/-stärke/Rundung konfigurierbar.
- Konfigurator: neue Eigenschaften „Schlüssel“, „Marke“, „Standard gesetzt“;
  Beispielperson zeigt die Kreuze in der Vorschau.
- `examples/layout_vlexx.json`: sechs Berechtigungs-Kästchen links neben den
  Texten, gebunden an die Berechtigungen der Person.

### Behoben
- **Zeilenumbruch**: mehrzeilige Texte und Feldwerte werden automatisch in
  ihre Box eingepasst (Schrift bei Bedarf kleiner) und beschnitten –
  umgebrochene Zeilen laufen nicht mehr in Nachbarelemente (z. B. überlappte
  „Erlösmanagement“ die Zeile „Personal-Nr.“).

### Dokumentation
- Benutzerhandbuch: Abschnitte „Kreuze / Kästchen (Berechtigungen)“ und
  „Zeilenumbruch“; TECHNIK-Elementtypenliste aktualisiert.
- Self-Test: neue Prüfung „Kreuz/Berechtigung und Zeilenumbruch“ – **25/25**.

## [1.5.0] – 2026-12-07

### Neu
- **Eigene Logos je Profil** („VLEXX bekommt sein Logo, die Länderbahn ihres“):
  In **Einstellungen → Logo** wählt man pro Profil eine Logo-Datei (PNG/JPG/BMP/TIFF,
  transparente PNGs möglich) – mit Vorschau, Auswählen und Entfernen. Das Logo wird
  als PNG im Datenverzeichnis gespeichert und beim Exportieren/Duplizieren/Löschen
  des Profils mitgeführt.
- **Zwei Anzeige-Wege im Layout**: das neue Element **„Logo (Profil)“** (Palette
  „Bild & Form“ im Konfigurator) oder ein normales **Bild-Element mit der Quelle
  „Profil-Logo“**. Beide zeigen automatisch das Logo des aktiven Profils – beim
  Profilwechsel wechselt das Logo mit. Einpass-Logik wie bei Bildern
  (seitenverhältnisgetreu, kein Verzerren).
- **Beispieldaten**: `examples/layout_vlexx.json` (VLEXX-Layout mit Logo-Platzhalter
  oben rechts) und `examples/logos` mit zwei neutralen Platzhalter-Logos.

### Dokumentation
- Benutzerhandbuch: Abschnitt „Logos (pro Profil)“; README-Übersicht ergänzt.
- Self-Test: neue Prüfung „Profil-Logo (eigenes Logo je Profil)“ – jetzt **24/24**.

## [1.4.0] – 2026-12-07

Vollversion: Darstellung, Barrierefreiheit, Konfigurator-Komfort und
geprüfte Qualität – ohne Änderung an Formaten und Ausgabequalität.

### Neu

- **Kontrast nach WCAG AA**: Alle Textfarb-Paare beider Farbschemata werden
  automatisch geprüft (`build/check_contrast.py`, auch in der CI); neun
  Verstöße wurden behoben (u. a. waren Titel im Dunkelmodus kaum lesbar).
  Neue einzeln konfigurierbare Farben: „Titeltext“ und „Akzent (Text/Links)“.
- **Windows-Hochkontrastmodus**: Im Hochkontrast verwendet die Oberfläche
  ausschließlich Windows-Systemfarben und bleibt in jedem gewählten Schema
  lesbar.
- **Undo/Redo im Layout-Konfigurator** (Strg+Z, Strg+Y, 50 Schritte) für
  alle Änderungen inklusive Ziehen per Maus.
- **Raster & Einrasten im Konfigurator**: optionales 5-mm-Raster in der
  Vorschau, Elemente rasten beim Ziehen auf 1 mm ein.
- **Versionsfeld in Profil-/Layout-JSONs** (`schema_version`) mit
  Migrationsstelle für künftige Formate; alte Dateien laden unverändert.

### Verbessert

- **Kontrast und Lesbarkeit**: Erfolgsgrün, Gefahrenrot und Akzentblau sind
  auf allen Flächen kontraststark; Titel, Statuszeile und Schaltflächen
  folgen dem Farbschema (auch Tooltips, Combobox-Auswahlliste,
  deaktivierte Zustände, Fokusring).
- **Statusübersicht**: Zebrastreifen im Dunkelmodus korrekt, die Auswahl
  ist immer sichtbar.
- **Kleine Bildschirme**: Fenstergrößen passen sich an (auch 1366×768
  vollständig bedienbar), Mindestgrößen gesenkt.
- **Gleiche Namen**: Zwei Personen mit identischem Namen erhalten jetzt
  verschiedene Fotos (vorher blieb eine Person ohne Foto) – gefunden durch
  einen neuen Test.
- **GUI-Smoke**: prüft alle Fenster in Hell UND Dunkel sowie simuliert bei
  150 % Skalierung; zusätzlich Linux-GUI-Smoke unter Xvfb in der CI.

### Dokumentation

- **Troubleshooting** (SmartScreen/Defender, Laufzeitfehler, Schreibrechte,
  Fotozuordnung) und **Release-Check** (Prüfbericht mit offenen Punkten
  und Checkliste für manuelle Windows-Tests).

## [1.3.0] – 2026-12-07

Qualitätsoffensive: Bedienung, Robustheit, Performance, Tests und Doku –
ohne Änderung an Formaten, Ausgabequalität und bewährten Abläufen.

### Neu

- **Vorschau mit Zuschnittkorrektur**: Klick auf eine Statuszeile zeigt
  Quellfoto, zugeschnittenes Ausweisfoto und gerenderte Vorderseite. Der
  Zuschnitt kann manuell nachkorrigiert werden (Verschieben X/Y, Zoom) –
  „Neu berechnen“ zeigt sofort die Wirkung, die Korrektur wird gespeichert
  und ab dem nächsten Lauf automatisch verwendet.
- **Abbrechen und Restzeit**: laufende Durchläufe lassen sich jederzeit
  sauber abbrechen (Schaltfläche, Taste Esc); keine Ausgabedateien bei
  Abbruch. Während des Laufs zeigt die Statuszeile die geschätzte Restzeit.
- **System-Hell/Dunkel**: das Farbschema folgt auf Wunsch automatisch der
  Windows-Einstellung (Voreinstellung „system“).
- **DPI-Awareness**: Anwendung meldet sich bei Windows als DPI-bewusst an
  und skaliert Fenster, Abstände und Zeilenhöhen an die Bildschirmauflösung
  (100 %–200 %, High-DPI-Monitore).
- **Fenster merken**: Größe und Position des Hauptfensters werden gespeichert
  und beim nächsten Start wiederhergestellt.
- **Ausgabeordner öffnen**: Schaltfläche im Ergebnisbereich und Menüeintrag
  öffnen den Ordner mit den erzeugten PDFs direkt im Explorer.
- **Menüleiste** (Datei/Bearbeiten/Extras/Hilfe) mit allen Funktionen und
  Tastaturkürzeln; **Tooltips** an allen wichtigen Schaltflächen;
  **Tastatur**: F5/Enter = generieren, Esc = abbrechen.

### Verbessert

- **Robustheit**: Foto-Fehlermeldungen nennen jetzt die Ursache und die
  passende Handlung (z. B. „Bild erneut als JPG speichern“); mehrere
  erkannte Gesichter führen nicht mehr zu unklaren Ergebnissen (Hinweis,
  das größte wird verwendet); defekte Bilder oder Rendern lassen einen
  Lauf nie mehr scheitern (weiße Ersatzkarte + Fehlermeldung im Status).
- **Excel-Auswertung**: Warnungen nennen Blatt und Zeile (auch ausgeblendete
  Blätter), unbekannte FLEX-Werte werden je Spalte einmal protokolliert.
- **Datenschutz im Log**: Protokolldatei und Konsolenlog enthalten keine
  Namen oder Dateipfade mehr (neutrale Kennungen wie „Person (Blatt 'X',
  Zeile 5)“); Statusübersicht und CSV-Export bleiben vollständig.
- **Performance**: Fotos werden parallel in mehreren Prozessen verarbeitet
  (automatische Anzahl nach CPU, Fallback seriell); Augenerkennung läuft
  jetzt in der Erkennungsauflösung – bei großen Fotos deutlich schneller.
  Messung (200 Fotos, 2-Kern-Testsystem): 67,7 s → 60,1 s; auf Mehrkern-PCs
  ist der Gewinn höher (die Erkennung nutzt wenige Kerne intern bereits).
- **Meldungen**: Fehlschläge in der Verarbeitung enthalten konkrete
  Handlungsempfehlungen.

### Entwickelt

- Umfangreiche automatische Testsuite (158 pytest-Tests inkl. Golden
  Images), Ruff (Stil) und Mypy (Typen) laufen fehlerfrei.
- CI-Workflow mit Test-Matrix **Linux + Windows**, Abdeckungsbericht und
  Lint-Job; der Windows-Build führt Self-Test, EXE-Self-Test und GUI-Smoke
  aus und hinterlegt Screenshots (hell und dunkel).
- Benchmark-Skript `build/bench_pipeline.py` für reproduzierbare
  Vorher/Nachher-Zeiten.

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
