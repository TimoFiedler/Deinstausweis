# Release-Check – Dienstausweis-Generator (Vollversion)

Arbeitsdokument der Vollversion-Runde („Qualitätsoffensive II“): jede Zeile ist
ein Befund aus der Bestandsaufnahme, der zugehörige Fix und die Verifikation.
**Nicht verifizierbare Punkte stehen ausdrücklich am Ende** – sie werden nicht
als erledigt dargestellt.

> **Hinweis zur Versionierung:** Der Auftrag nennt „Release 1.1.0“; im
> Repository existieren die Tags v1.0.0–v1.3.0 bereits (aktueller Stand der
> Hauptentwicklung). Eine Versionsnummer darf nicht sinken, deshalb wird die
> Vollversion als **v1.4.0** veröffentlicht. Ebenso gilt: In dieser Umgebung
> ist ausschließlich der Arena-Branch `arena/2b1453bc-deinstausweis` pushbar –
> die Auslieferung erfolgt über Pull Request + Tag, ein direkter Push nach
> `main` ist hier technisch nicht möglich.

## Bestandsaufnahme (Baseline)

- pytest: 158 Tests grün · Self-Test: 23/23 · ruff/mypy: ohne Befund
- Build-Windows-Workflow inkl. EXE-Selftest + GUI-Smoke + Screenshots: grün
- Lokal in dieser Umgebung: **kein tkinter, kein Xvfb, kein root** –
  GUI-Prüfungen laufen ausschließlich über die CI (Windows + Linux/Xvfb);
  Sichtprüfung durch den Entwickler bleibt erforderlich (siehe Ende).

## Endergebnis der Runde

- pytest: **175 Tests grün** · Self-Test: **23/23** · ruff/mypy: ohne Befund
- **CI komplett grün**: Lint (inkl. Kontrastprüfung), Tests auf ubuntu-latest
  und windows-latest, GUI-Smoke unter Linux/Xvfb (alle Fenster, hell + dunkel
  + simuliert 150 %), Windows-EXE-Build mit EXE-Selftest und GUI-Smoke.
- Zusätzlich bei der Arbeit gefunden und behoben: bei zwei Personen mit
  identischem Namen erhielt nur eine Person ein Foto (Zuordnung bevorzugt
  jetzt die noch unversorgte Person).

## Mängelliste

| # | Bereich | Befund | Fix | Verifikation |
|---|---------|--------|-----|--------------|
| 1 | Kontrast | Keine automatische Prüfung der Farbpaare; mehrere Paare unter WCAG AA (z. B. „success“-Grün #16A34A auf Weiß ≈ 3,3:1) | `build/check_contrast.py` berechnet alle Textpaare aus `theme.py` (Hell + Dunkel), Palette nachgezogen; Prüfung in CI + pytest | `python build/check_contrast.py` → Exit 0; `tests/test_kontrast.py` grün |
| 2 | Hochkontrast | Windows-Hochkontrastmodus wird nicht erkannt; eigene Farben würden Systemfarben überdecken | `theme.system_high_contrast()`; `apply_theme` nutzt im Hochkontrast-Modus ausschließlich Systemfarben (keine Custom-Palette) | Unit-Test der Erkennung; Verhalten dokumentiert |
| 3 | Theme | Fehlende Zustände: Hover/Pressed/Disabled/Focus für Buttons, Scrollbars, Notebook-Reiter, Radiobutton/Checkbutton, Combobox-Liste, Treeview-Selektion, Tooltip-Farben fix hell | ttk-Style-Maps ergänzt (`active`/`disabled`/`focus`/`selected`), Popdown-Listbox, Treeview-Tags, Scrollbar-Pfeile, Notebook-Tab, Tooltips themegesteuert | `tests/test_theme.py` erweitert (Style-Maps vorhanden), Kontrasttest deckt neue Paare ab |
| 4 | Kleine Bildschirme | Hauptfenster (1020×900) und Konfigurator (1240×760) überschreiten 1366×768 in der Höhe; Mindestgrößen knapp | Standardgeometrie an Bildschirmgröße kappen (max. Bildschirm − 60 px), Mindestgrößen gesenkt wo nötig, Fenster skalieren mit Scrollbereich | `tests/test_dpi.py` (Geometrie-Helfer), CI-GUI-Smoke |
| 5 | Konfigurator | Kein Undo/Redo, kein Raster/Einrasten | Befehlsspeicher (Undo/Redo, Strg+Z/Strg+Y + Schaltflächen), Einrasten auf 1-mm-Raster (umschaltbar, standardmäßig an) | GUI-Smoke bedient Undo/Redo; Verhalten im Handbuch |
| 6 | Migration | Keine Versionsfeld-Migration für Profil-/Layout-JSONs | `schema_version` in Profil-/Layout-JSON; Laden ohne Feld bleibt möglich (wird als Version 1 gelesen), Migration + Tests | `tests/test_profiles_io.py` (alte + neue Dateien) |
| 7 | Foto-Randfälle | CMYK/Graustufen/EXIF/Miniaturbilder werden über `load_image` zwar konvertiert, aber nicht automatisch getestet | Tests für CMYK, L, EXIF-Rotation, sehr kleine Bilder, defekte Dateien, RGBA | `tests/test_photo.py` erweitert |
| 8 | Excel-Randfälle | Zahlen als Text, Doppelnamen ohne explizite Regressionstests | Tests ergänzt (Zahlen als Text, zwei Personen gleichen Namens) | `tests/test_excel_parser.py`, `tests/test_matching.py` |
| 9 | GUI-Smoke | Öffnet zwar alle Fenster, aber nur in einem Theme und einer Skalierung; Screenshots nur Hauptfenster | Smoke erweitert: Hell + Dunkel, zwei Skalierungen (100 %/150 % simuliert via `tk scaling`), Screenshots je Fenster als Artefakt | CI-Workflow „Build Windows EXE“ + neuer Linux-Xvfb-Job in `ci.yml` |
| 10 | CI | Kein Kontrasttest, kein Linux-GUI-Smoke | `ci.yml`: Kontrast-Job + Xvfb-GUI-Smoke auf ubuntu-latest (tk + xvfb), Windows bleibt erhalten | CI grün |
| 11 | Doku | Kein Troubleshooting (SmartScreen/Defender, VC-Runtime, Schreibrechte) | `docs/TROUBLESHOOTING.md` + Verlinkung in README | Datei vorhanden, README verlinkt |
| 12 | Sonstiges | Keine offenen TODO/FIXME im Code (geprüft) | – | `grep -rn "TODO\|FIXME" src/` leer |

## Performance (Vorher/Nachher)

Benchmark: `build/bench_pipeline.py --photos 200 --dpi 150` (200 erfundene
Personen, 2-Kern-Sandbox):

| Lauf | Laufzeit | ms/Person |
|---|---|---|
| Vorher (seriell, Stand v1.2.x) | 67,7 s | 338 |
| Nachher (Prozess-Pool, Stand v1.3.0) | 60,1 s | 300 |

Einordnung: Auf 2 Kernen ist der Gewinn klein, weil OpenCV die Gesichts-
erkennung intern bereits parallelisiert (gemessen: 2 cv2-Threads ≈ 1,86×
gegenüber 1 Thread). Der Pool skaliert mit der Kernzahl; ein Messwert auf
einem 8-Kern-PC steht aus (siehe offene Punkte).

## Offene bzw. nicht verifizierbare Punkte

- [ ] **Echtes Windows-Rendering** (Schriftschnitte, Fensterrahmen, echte
  DPI-Skalierung 125/150/200 %, Windows 10 + 11): nur über CI-Windows-Smoke
  (windows-latest, 100 %) und simulierte Skalierung abgesichert – kein
  Sichttest auf echter Hardware möglich. **Vom Entwickler manuell prüfen.**
- [ ] **Hochkontrastmodus unter Windows**: Erkennung + Verhalten sind
  implementiert und unit-geprüft; die tatsächliche Darstellung im
  Windows-Hochkontrastmodus wurde nicht gesehen. **Manuell prüfen.**
- [ ] **EXE-Startzeit**: Mechanismus unverändert (lazy GUI-Importe), aber
  keine gemessene Startzeit auf Windows-Hardware verfügbar.
- [ ] **Performance auf Mehrkern-PCs**: Trend begründet (cv2 nutzt wenige
  Kerne intern), Messung auf 8+ Kernen fehlt (Sandbox hat 2).

## Nachtrag v1.10.0 (2026-12-21)

**Beauftragt:** „Die Berechtigungen werden richtig ausgelesen, aber es werden
keine Kreuze gesetzt – mache das alles simpler im Layout-Konfigurator, wo man
einstellen kann, welches Kreuz für welche Berechtigung zuständig ist.“

### Analyse

Zwei Ursachen wirkten zusammen:
1. Neu angelegte Kästchen bekamen **kein Feld** (`field=""` = statisch) und
   wurden daher nie gesetzt.
2. Der **Freitext-Schlüssel** des Kästchens musste dem Namen aus der
   Zuordnungstabelle exakt entsprechen – jeder Unterschied („gem.“ vs. „gem“
   usw.) ließ das Kästchen leer, obwohl die Berechtigung korrekt gelesen
   wurde.

### Umgesetzt

- Eigenschaft **„Berechtigung“** im Layout-Konfigurator ist jetzt eine
  **Auswahlliste** mit den Namen aus Einstellungen → „Berechtigungen“
  (Freitext weiterhin möglich); **Statuszeile** zeigt zuordnungsgrün bzw.
  Warnung „Kästchen bleibt leer“.
- Neue Kästchen: `field=flex_items` als Standard + **automatischer
  Schlüssel-Vorschlag** (Text rechts daneben, sonst nächster freier Name).
- Auswahl koppelt das Feld automatisch (ein Klick genügt).
- Hinweis auf der Seite „Berechtigungen“ zeigt den Weg zur Zuordnung.

### Prüfungen

226 automatische Tests (neu: `schluessel_vorschlag` inkl. Label-Erkennung,
Tabellenname-Vorrang, freie Namen, komplette Kopplung „Tabelle → Haken“),
ruff/mypy sauber, Self-Test **25/25**, Sichtprobe: Name mit abweichender
Schreibweise, per Zuordnung gebunden → Marke erscheint (Pixel-Nachweis).
GUI-Smoke erweitert (Kreuz anlegen, Berechtigung wählen, Status prüfen).

### Hinweis zur Historie

v1.8.0 und v1.9.0 lagen **nur als Releases/Tags** vor (PR #3 wurde vorzeitig
mit Stand v1.7.0 gemergt). Dieser Branch übernimmt beide Versionen über einen
Merge und bringt sie damit erstmals zusammen mit v1.10.0 nach main.

### Offene Punkte

1. **Bitte selbst kontrollieren:** Layout-Konfigurator öffnen, ein Kästchen
   anklicken – die Auswahlliste muss die Namen aus „Berechtigungen“ zeigen,
   die Statuszeile muss bei passendem Namen grün werden; danach Testausgabe
   erzeugen und die Marken prüfen.
2. Vorhandene Layouts aus v1.6/v1.7: Kästchen ohne Feld bleiben statisch –
   dort „Berechtigung“ auswählen (koppelt das Feld automatisch).
3. Manueller Windows-Sichttest (Auswahlliste, Statuszeile, DPI 150 %).

## Nachtrag v1.9.0 (2026-12-14)

**Beauftragt:** „Er setzt keine Hacken – fixe das“ (mit `Back.pdf`) plus
Excel-Live-Vorschau in den Einstellungen: Spalten aktiv auswählen, Werte als
gesetzt/nicht gesetzt zuordnen, daraus erkennen, wer welche Berechtigung hat.

### Analyse „keine Hacken“

- Das mitgelieferte Layout (`Vlexx1.json`) enthält auf der Rückseite **11
  Elemente, aber keine einzige „Kreuz (Berechtigung)“-Komponente** – nur die
  Textzeilen und die Fußzeile. Kästchen sind eigene Layout-Elemente; ohne sie
  kann die Anwendung nichts anhaken (die Texte selbst erscheinen korrekt).
- **Behoben:** Korrigierte Datei `Vlexx1.json` erzeugt (die 6 Kästchen aus
  `examples/layout_vlexx.json` passend zu den Zeilen ergänzt). Sichtprobe:
  Kästchen erscheinen, Marken sitzen bei genau den Personen/Berechtigungen,
  die als gesetzt erkannt werden (Pixel-Prüfung je Kästchen).
- Zusätzlich: Kreuz-Schlüssel-Suche ist jetzt tolerant (Groß/Klein,
  Leerzeichen, Umlaute) – Namensabweichungen zwischen Layout-Schlüssel und
  Excel-Werten führen nicht mehr zu leeren Kästchen.

### Neu: Excel-Live-Vorschau

Seite „Berechtigungen“ zeigt rechts die echten Daten der Mitarbeiter.xlsx
(Datei/Blatt wählen), links die Werteliste der gewählten Spalte. Zellwerte
werden per Klick „gesetzt“/„nicht gesetzt“/„Standard“ zugeordnet; die Spalte
„✓“ zeigt live, wer welche Berechtigung hat. Ausgewertet wird mit derselben
Funktion wie beim Einlesen (`wert_ist_gesetzt`) – Vorschau = Ergebnis.

### Prüfungen

222 automatische Tests (neu u. a. `wert_ist_gesetzt`, `spalte_index`,
`spaltenwerte`, `lese_vorschau`, normalisierte Kreuz-Schlüssel), ruff/mypy
sauber, Self-Test **25/25**, Sichtprobe des korrigierten Layouts (Bild +
Pixel-Nachweis der Marken).

### Offene Punkte

1. **Bitte selbst kontrollieren:** In der Live-Vorschau die echte
   Mitarbeiter.xlsx laden und prüfen, ob alle Zeilen/Spalten wie erwartet
   erscheinen und die „✓“-Spalte die richtigen Personen markiert. Die echte
   Datei wurde von uns nie gesehen.
2. **Das eigene Layout austauschen:** Die korrigierte `Vlexx1.json` (mit
   Kästchen) im Layout-Konfigurator importieren bzw. die Kästchen wie im
   Handbuch nachlegen – die aktuelle eigene Datei enthält keine.
3. Manueller Windows-Sichttest der neuen Seite (Vorschau-Breite,
   Mehrfachauswahl der Werte, DPI 150 %).

## Nachtrag v1.8.0 (2026-12-14)

**Beauftragt:** Einstellungen aufräumen – „Allgemein“ bleibt, „Oberfläche“ wird
eingebettet, „FLEX 0/1“ und „Abkürzungen“ fliegen komplett raus (Reiter **und**
Funktion, so gewählt); das Ganze als **Seitenmenü** und allgemein schöner.

### Durchgeführt

- **Seitenmenü:** Die Einstellungen nutzen links eine Menüleiste (Allgemein,
  Logo, Spaltenzuordnung, Berechtigungen, Ausgabe, Log) mit hervorgehobenem
  aktiven Eintrag, Hover-Effekt und Trennlinie; rechts steht der Inhalt mit
  Seitenüberschrift und Beschreibung. „Oberfläche“ (Farbschema, Schriftgröße)
  ist ein Abschnitt der Seite „Allgemein“. Der GUI-Smoke der Build-CI klickt
  alle Seiten durch.
- **Komplett entfernt:** 0/1-Spalten-Umbenennung (`flex_labels`) und
  Abkürzungs-Auflösung (`abbr_labels`, `resolve_abbreviations`) samt Reitern,
  Parser-Auswertung und Self-Test-Prüfung. Alte Einträge in `settings.json`
  werden beim Laden entfernt (ignoriert, aber abwärtskompatibel). Ersatz für
  benannte Berechtigungen: Seite „Berechtigungen“ (Name = Anzeigetext).
  `kuerzel_klartext` bleibt als Feld erhalten (zeigt die Abkürzungen selbst).
- **Prüfungen:** 216 automatische Tests grün, ruff und mypy sauber,
  Self-Test **25/25** (eine Prüfung weniger – die entfallene FLEX-Zuordnung).

### Offene Punkte

1. **Manueller Sichttest des neuen Einstellungs-Dialogs unter Windows**
   (Hochkontrast, DPI 150 %): Seitenmenü, Farbwechsel Hell/Dunkel wirken auf
   das Menü, alle Seiten sind bedienbar. Der Linux-GUI-Smoke und der
   Windows-Build-Smoke decken Funktion ab, nicht die Optik.
2. Wie bisher: reale `VLEXX-Mitarbeiter.xlsx` nie gesehen (siehe Nachtrag 1.7.0).

## Nachtrag v1.7.0 (2026-12-14)

**Beauftragt:** Berechtigungen korrekt aus der Excel lesen; neuer
Einstellungs-Reiter „Berechtigungen“ mit Zuordnungstabelle (Spalte,
gesetzt-/nicht-gesetzt-Werte); Layout-Editor mit Canva-Abstandshilfen
(auf vorhandene Abstände einrasten, Abstände anzeigen).

### Durchgeführt

- **Werte-Erkennung gefixt**: „gesetzt“ erkennt jetzt u. a. auch `yes`, `on`,
  `✓`, `☑`, `gekreuzt`, `gesetzt`; „nicht gesetzt“ zusätzlich `off`,
  `nicht gesetzt`. Vorher fielen Werte wie „yes“ durch und die Kreuze standen
  falsch (der eigentliche „wird nicht richtig gelesen“-Defekt).
- **Zuordnungstabelle** `settings.berechtigungen` mit Property + Reiter in den
  Einstellungen (Treeview: Berechtigung | Excel-Spalte | Gesetzt-Werte |
  Nicht gesetzt-Werte, Bearbeitungszeile mit Excel-Spalten-Auswahl aus der
  zuletzt gewählten Mitarbeiter.xlsx, Hinzufügen/Ändern/Entfernen).
  `wende_berechtigungen_an` wendet sie beim Einlesen auf beide Blattformate an:
  Spaltensuche exact → casefold → normalisiert; gesetzte Werte (Vorrang:
  nicht-gesetzt-Liste) → Name in `flex_items` + `extras[name]`.
- **Canva-Abstandshilfen** (`gui/guides.py`, reine Logik ohne tkinter):
  Referenzabstände = Lücken achsen-überlappender Nachbarelemente (0.1 mm);
  beim Ziehen rastet die Kante auf den nächstgelegenen Referenzabstand
  (Toleranz 0.7 mm) ein, sonst auf das 1-mm-Raster; Abstände bis 25 mm werden
  als Linien mit Wert („1 mm“) gezeichnet.
- **Prüfungen:** 216 automatische Tests (u. a. `tests/test_berechtigungen.py`
  und `tests/test_guides.py`), ruff und mypy sauber, Self-Test **26/26**,
  GUI-Smoke mit Screenshot (u. a. neuer Reiter), Sichtprobe mit eigener
  Spalte („Buchung FCS“) und Wertliste „ja/nein“.
- **Nebenfund gefixt:** Der Self-Test-Bericht brach auf Windows ab, sobald
  Zeichen außerhalb der Konsolenkodierung (cp1252, z. B. „→“) im Bericht
  standen – der Ausdruck ist jetzt ausgabekodierungssicher. Das hatte in der
  CI den Self-Test-Schritt rot gemacht, obwohl alle Prüfungen bestanden.

### Offene Punkte

1. **Reale `VLEXX-Mitarbeiter.xlsx` nach wie vor nicht gesehen** (Ausgangs-
   problem dieser Aufgabe). Die Zuordnungstabelle ist der dafür vorgesehene
   Mechanismus: Bitte in der echten Datei prüfen, welche Spalten die sechs
   Berechtigungen führen und welche Zellwerte dort stehen, und die Tabelle
   in den Einstellungen entsprechend füllen (die Beispiel-Spaltennamen
   „Berechtigung/EBO64a/…“ sind erfunden). Danach die Kreuze je Person
   kontrollieren.
2. Manueller Windows-Sichttest wie bisher (Hochkontrast, DPI 150 %,
   SmartScreen, Druck mit vielen Umbrüchen, Logo-Dialog).

## Checkliste für den manuellen Windows-Test (Win 10/11, 100 % + 150 %)

- [ ] Start der EXE, Fenster vollständig sichtbar (auch 1366×768)
- [ ] Hell/Dunkel: Voreinstellung „system“ folgt der Windows-Einstellung;
      alle Fenster (Hauptfenster, Konfigurator, Einstellungen, Self-Test,
      Vorschau, Namensabfrage) in beiden Modi fehlerfrei lesbar
- [ ] Hochkontrastmodus aktivieren → Oberfläche bleibt lesbar (Systemfarben)
- [ ] DPI 150 %: keine abgeschnittenen Beschriftungen, keine unscharfen
      Bedienelemente, Scrollen im Hauptbereich funktioniert
- [ ] Lauf mit 10+ Fotos: Fortschritt, Restzeit, Abbrechen (keine halben Dateien)
- [ ] Vorschau + Zuschnittkorrektur (Verschieben/Zoom, Speichern, Neuer Lauf)
- [ ] Konfigurator: Undo/Redo (Strg+Z/Strg+Y), Einrasten, Drag & Drop,
      Speichern + Übernehmen; Rückseite FLEX/LÄNDERBAHN
- [ ] PDF Front/Back identisch zu v1.3.0 (Duplex, Schnittmarken, Seitenmaß)
- [ ] CSV-Export unverändert (Semikolon, UTF-8-BOM)
- [ ] Self-Test-Button: 24/24
- [ ] Nach dem Lauf: „Ausgabeordner öffnen“, Fensterposition beim Neustart
- [ ] SmartScreen-Hinweis beim ersten Start der EXE (siehe TROUBLESHOOTING.md)

---

## Nachtrag: Profil-Logos (1.5.0)

Geprüft (Automatik): 183 pytest grün (inkl. 7 Logo-Tests, End-to-End „zwei Profile →
zwei Logos → zwei verschiedene PDFs“), Self-Test **24/24**, ruff/mypy ohne Befund.

### Offene Punkte (nicht verifiziert)
- [ ] **Echte Logo-Dateien**: Es lagen nur das Layout `Vlexx1.json` und Textvorgaben
      vor, **keine Bilddateien**. `examples/logos` enthält neutrale Platzhalter
      (Textbanner, ausdrücklich KEINE Nachbildung echter Markenlogos). Die
      VLEXX-/LÄNDERBAHN-Markenlogos müssen über **Einstellungen → Logo** ersetzt
      werden; Gestaltung/Freigabe der echten Logos ist nicht Teil dieses Checks.
- [ ] **Layout `Vlexx1.json`** wurde importiert und die 26 Elemente wurden
      maschinell geprüft (Koordinaten innerhalb der 85,6 × 53,98-mm-Karte), aber
      **nicht gegen echte VLEXX-Mitarbeiterdaten/Fotos gerendert** – Inhalte
      (Tätigkeiten, Anschrift) stammen aus der Nutzer-Anlage.
- [ ] Manueller Windows-Lauf: Logo-Dialog (Auswählen/Entfernen/Vorschau),
      Profilwechsel zeigt automatisch das jeweils andere Logo.

---

## Nachtrag: Berechtigungs-Kreuze & Zeilenumbruch (1.6.0)

Geprüft (Automatik): 197 pytest grün (inkl. 14 Kreuz-/Umbruch-Tests,
End-to-End „zwei Personen → unterschiedlich gesetzte Kreuze“), Self-Test
**25/25**, ruff/mypy ohne Befund.

### Offene Punkte (nicht verifiziert)
- [ ] **Echte VLEXX-Mitarbeiter.xlsx lag nicht vor.** Das Beispiel bindet die
      Kreuze über `flex_items`-Mitgliedschaft (Schlüssel = Berechtigungstext).
      Ob die Spaltennamen der echten Excel genau diesen Texten entsprechen,
      ist nicht geprüft; ggf. in **Einstellungen → FLEX-Labels** zuordnen oder
      `extras.<Spaltenname>` als Feld setzen.
- [ ] Manueller Windows-Lauf: Kreuze je Person korrekt gesetzt, Marke
      (Kreuz/Haken/Punkt) sichtbar, Autofit bei langen Werten (z. B.
      Tätigkeit „… Erlösmanagement“) ohne Überlappung auf dem echten Druck.
- [ ] Prüffeld „Standard gesetzt“ (statische Kästchen) im Konfigurator.

---

## Nachtrag: Zeilenumbruch überarbeitet (1.6.1)

Vorgabe des Auftraggebers: **kein Verkleinern der Schrift** – bei Umbruch
rückt der folgende Inhalt nach unten. Umgesetzt als Fluss-Prinzip (pro
Zeile zählt der größte Bedarf einmal); lange Einzelwörter werden hart
umgebrochen.

Geprüft (Automatik): 197 pytest grün (Umbruch-Tests prüfen jetzt
Verschiebung nach unten + unveränderte Schriftgröße), Self-Test **25/25**,
ruff/mypy ohne Befund, Sichtkontrolle der VLEXX-Vorderseite (Umbruch
„Sachbaerbeiterin Erlösmanagement“, Personal-Nr. sauber darunter).

### Offene Punkte (nicht verifiziert)
- [ ] Manueller Windows-Lauf/Druck: bei vielen/langen Umbrüchen bleibt der
      verschobene Inhalt auf der Karte (Kartenkante beachten).
