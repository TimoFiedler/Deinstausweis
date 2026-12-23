# Benutzerhandbuch – Dienstausweis-Generator

## 1. Grundidee

Der Generator verbindet drei Dinge:

1. **Passbilder** aus einem Ordner (Dateiname = Person),
2. **Stammdaten** aus einer `Mitarbeiter.xlsx` (Name, Zugehörigkeit, Tätigkeiten),
3. ein **Layout** (Kartengröße, Position von Foto/Text/Linien, Schriften).

Daraus entstehen pro Person zwei Kartenseiten (Vorder- und Rückseite), die als
`Front.pdf` und `Back.pdf` druckfertig aufgebaut werden.

## 2. Profile und Layouts

### Profile

Ein **Profil** ist ein benanntes Bündel von Einstellungen und Layouts – z. B.
„Werk Berlin“ und „Werk München“ mit unterschiedlichen Logos und Texten.

- **Neu / Duplizieren / Importieren / Exportieren / Löschen** – im Menü **Profil verwalten**
  des Hauptfensters.
- **Importieren / Exportieren** – Profile werden als JSON-Datei gespeichert und
  können auf andere Rechner mitgenommen werden.
- Jedes Profil kann **mehrere Layouts** speichern; das aktive Layout bestimmt
  das Aussehen des Ausweises.

Alle Daten liegen als JSON im Ordner `data\profiles` **neben der EXE** – die
Anwendung ist damit vollständig portabel (z. B. vom USB-Stick).

### Layouts

Ein Layout besteht immer aus **Vorder- und Rückseite** plus:

- *(Kartengröße, Kartenfarbe, Rückseiten-Art und Foto-Zuschnitt stehen im Konfigurator
  auf dem Reiter **Karte und Foto**.)*
- **Kartengröße**: frei wählbar (Breite/Höhe in mm), Vorlage **CR80**
  (85,6 × 53,98 mm), A4, A6, DIN lang oder eigene Maße.
- **Foto-Fenster**: *Augenhöhe* (Anteil der Foto-Höhe, Standard 42 %),
  *Kopfabstand* (Abstand Oberkante Kopf bis Oberkante Foto) und
  *Gesichtshöhe* (wie stark das Gesicht das Foto füllt).

Layouts können einzeln exportiert/importiert werden
(„Layout exportieren …“ im Konfigurator).

### Logos (pro Profil)

Jedes Profil kann **ein eigenes Logo** tragen – z. B. das VLEXX-Logo im Profil
„Vlexx“ und das LÄNDERBAHN-Logo im Profil „Länderbahn“. Das Logo wird als PNG
im Ordner `data\profiles\logos` gespeichert und wandert beim Exportieren,
Duplizieren und Löschen des Profils automatisch mit.

- **Verwalten** über **Einstellungen → Logo**: Profil aus der Liste wählen,
  Logo als PNG/JPG/BMP/TIFF auswählen oder entfernen. Die **Vorschau** zeigt
  das Logo, wie es auf der Karte erscheint.
- **Anzeigen** im Layout über das Element **„Logo (Profil)“** im
  Layout-Konfigurator (Palette „Bild & Form“) – oder über ein normales
  Bild-Element mit der Quelle **„Profil-Logo“**. Beide zeigen automatisch das
  Logo des aktiven Profils: Beim Profilwechsel wechselt das Logo mit.
- **Beispiel**: `examples/layout_vlexx.json` enthält oben rechts einen
  Logo-Platzhalter; `examples/logos` enthält zwei neutrale Platzhalter-Logos
  zum Ausprobieren. Die echten Markenlogos ersetzen die Platzhalter bequem
  über **Einstellungen → Logo**.

Logo-Bilder werden wie Fotos verlustfrei und seitenverhältnisgetreu in ihr
Element eingepasst (kein Verzerren); transparente PNGs werden unterstützt.

## 3. Layout-Konfigurator

Öffnen über **„Layout-Konfigurator …“** im Hauptfenster.

- **Aufbau (wie in Canva)**: Links die Palette **Hinzufügen** (Text, Feld, Foto, Logo,
  Bild, Kreuz, Rechteck, Ellipse, Linie) und darunter die **Ebenen** (oben = vorne,
  mit Symbol und lesbarem Namen). In der Mitte die Arbeitsfläche, rechts die
  Eigenschaften. Oben wechselst du zwischen **Vorder- und Rückseite**, machst
  Schritte rückgängig (↶/↷) und schaltest das Raster ein/aus.
- **Arbeitsfläche**: Die Karte wird scharf und so groß wie möglich angezeigt.
  Ein Klick wählt ein Element (Hover zeigt einen dünnen Rahmen). Das ausgewählte
  Element hat **Anfasser** zum Skalieren (Ecken und Kanten) und eine **Mini-Leiste**
  (Duplizieren, eine Ebene nach vorn/hinten, Löschen). **Doppelklick** springt in
  das Text- bzw. Feldfeld. Neue Elemente erscheinen mittig auf der Karte.
- **Verschieben**: Mit der Maus – beim Ziehen **rasten vorhandene Abstände ein**
  (z. B. wenn zwei Dinge 1 mm auseinander stehen) und werden als
  **Abstandshilfen mit Wert** angezeigt. Zusätzlich gilt das 1-mm-Raster.
- **Tastatur**: Pfeiltasten verschieben um 1 mm (mit Umschalt 5 mm), **Entf** löscht,
  **Strg+D** dupliziert, **Esc** hebt die Auswahl auf, **Strg+Z / Strg+Y**
  macht rückgängig bzw. wiederholt.
- **Auf Karte ausrichten**: Im Reiter „Element“ lässt sich das Element links/mittig/
  rechts bzw. oben/mittig/unten an der Karte ausrichten.
- **Berechtigungsliste** (Palette „Berechtigungsliste“): Ein Textblock, der nur die
  **zutreffenden Berechtigungen** zeigt – lückenlos untereinander ab der Oberkante des
  Elements, ohne Lücken für nicht zutreffende. Der Text je Berechtigung steht in
  *Einstellungen → Berechtigungen → „Text auf Karte“* (leer = Name der Berechtigung),
  die Reihenfolge ist die der Zuordnungstabelle. Schrift, Größe, Zeilenabstand und
  Umbruch stellst du wie bei jedem Text ein. Alternativ bleiben die Kästchen
  („Kreuz“) mit festen Texten möglich.
- **Eigenschaften** (rechts, exakte Eingabe in mm; Pixel-Werte bei 300 dpi):

  | Eigenschaft | Bedeutung |
  |---|---|
  | X / Y | Position der linken oberen Ecke (mm) |
  | Breite / Höhe | Größe des Elements (mm) |
  | Text / Feld | Inhalt – bei Feldern z. B. `name`, `zugehoerigkeit`, `flex_items`, `kuerzel_klartext`, `extras.<Spaltenname>` |
  | Schriftart / -größe / -schnitt | inkl. fett/kursiv |
  | Textfarbe | Farbauswahl |
  | Ausrichtung / Vertikal | links/mitte/rechts, oben/mitte/unten |
  | Zeilenumbruch | aktiv/deaktiviert, plus Zeilenabstand und Innenabstand |
  | Füllfarbe | optional („ohne“ = transparent) |
  | Rahmenfarbe / -stärke | optional |
  | Rundung | abgerundete Ecken (mm) |
  | Sichtbar | Element ein-/ausblenden |

Das Eigenschaftenpanel lässt sich bei langen Listen mit dem Mausrad oder der
Scrollleiste bedienen. **Änderungen werden automatisch gespeichert** (in der
Profil-JSON); beim Schließen werden offene Eigenschaftseingaben nochmals
übernommen.
- **Kartenfläche und Rundung**: Farbe der Karte (Hintergrund) und Eck-Rundung
  lassen sich direkt über „Kartenfläche“ und „Rundung“ einstellen.

### Kreuze / Kästchen (Berechtigungen)

Auf der Rückseite zeigt das Element **„Kreuz (Berechtigung)“** ein Kästchen –
gesetzt erscheint eine Marke (Standard: **Kreuz**, wahlweise auch „Haken“ oder
„Punkt“). Damit werden Berechtigungen wie auf der VLEXX-Rückseite abgehakt:
**passend zu den Berechtigungen der jeweiligen Person** aus der
Mitarbeiter.xlsx, pro Person also unterschiedlich.

**Der wichtigste Schritt passiert in den Einstellungen** – Seite
**„Berechtigungen“** (Seitenmenü links). Dort steht die Zuordnungstabelle: Für
jede
Berechtigung legen Sie fest:

| Spalte | Bedeutung |
|---|---|
| **Berechtigung** | Name der Berechtigung (z. B. „Presse“); er wird als Feld `berechtigungen.<Name>` im Layout verwendet. |
| **Excel-Spalte** | Die Spalte der Mitarbeiter.xlsx, aus der die Berechtigung gelesen wird. |
| **Gesetzt-Werte** | Welche Zellwerte „gesetzt“ bedeuten – kommagetrennt, z. B. `1, x, ja`. Leer = Standard (`1/wahr/x/ja/✓ …`). |
| **Nicht gesetzt-Werte** | Welche Zellwerte „nicht gesetzt“ bedeuten (z. B. `nein, 0`) – diese haben Vorrang. |

Die Spalten der zuletzt gewählten Mitarbeiter.xlsx werden direkt angeboten.
So funktioniert es auch mit Spalten wie
„EBO64a“ oder „Notdienst Ril 423“ mit eigenen Wertelisten (z. B. „ja/nein“)
zuverlässig – ohne dass die Kreuze „geraten“ werden.

**Excel-Live-Vorschau:** Rechts neben der Tabelle zeigt die Seite die echten
Daten Ihrer Mitarbeiter.xlsx (Datei wählen, Blatt wählen). So arbeiten Sie
schnell und sicher:

1. In der Zuordnungstabelle eine Berechtigung auswählen (oder neu anlegen).
2. In der Vorschau die passende **Spalte** finden und im Feld „Excel-Spalte“
   eintragen (Auswahlfeld zeigt alle Spalten der Vorschau).
3. In der **Werteliste** links die vorkommenden Zellwerte sehen und per Knopf
   zuordnen: **„als gesetzt“**, **„als nicht gesetzt“** oder **„Standard“**
   (Mehrfachauswahl möglich). „Standard“ bedeutet: nicht gelistet – dann
   gelten die üblichen Werte (1/wahr/x/ja …) als gesetzt.
4. Die Spalte **„✓“ in der Vorschau** zeigt sofort, **wer welche
   Berechtigung hat** – noch bevor Sie die Ausweis erzeugen.

Der Zustand wird zusätzlich pro Kreuz-Element konfiguriert (Eigenschaften im
Konfigurator):

| Eigenschaft | Bedeutung |
|---|---|
| **Berechtigung / Feld** | **Auswahlliste** mit den Namen aus Einstellungen → „Berechtigungen“. Die Auswahl bindet das Kreuz direkt an `berechtigungen.<Name>` (boolescher Wert pro Person). Bestehende Bindungen über `flex_items`, `kuerzel`, `kuerzel_klartext`, `extras.<Spalte>` sowie andere direkte Felder bleiben lesbar und werden beim Öffnen als kompatible Auswahl angeboten. |
| **Standard** | Bei leerer Auswahl: statisches Kästchen dauerhaft setzen oder leer lassen. |
| **Marke** | `kreuz`, `haken` oder `punkt`. |
| Rahmenfarbe/-stärke, Füllfarbe, Rundung, Textfarbe | Aussehen von Kästchen und Marke (die Marke erscheint in der Textfarbe). |

Das Beispiel `examples/layout_vlexx.json` bindet jedes Kästchen direkt an
`berechtigungen.<Name>`. Der Import wertet diese booleschen Berechtigungswerte
aus. Bestehende `flex_items`-/`kuerzel`- und `extras.<Spalte>`-Layouts bleiben
lesbar; wenn ihre Zuordnung in der Berechtigungstabelle eindeutig ist, wird sie
beim Öffnen im Konfigurator auf die aktuelle Auswahlliste abgebildet.

> **Die Rückseite zeigt Texte, aber keine Kästchen?** Dann enthält das
> verwendete **Layout keine Kreuz-Elemente** – die Kästchen sind eigene
> Elemente. Über „Hinzufügen → Kreuz (Berechtigung)“ links neben jede
> Textzeile legen und im Eigenschaftenfeld die passende Berechtigung auswählen,
> oder ein fertiges Layout importieren (z. B. `examples/layout_vlexx.json`).
>
> **Kästchen sind da, aber es erscheinen keine Haken?** Dann ist das Kästchen
> keiner Berechtigung zugeordnet: Im Layout-Konfigurator anklicken und unter
> **„Berechtigung“** den passenden Namen auswählen – die Statuszeile zeigt
> grün, sobald der Name zu einer Berechtigung der Tabelle passt.

### Zeilenumbruch

Zu lange Texte und Feldwerte werden **umgebrochen, aber nie verkleinert** –
die eingestellte Schriftgröße bleibt erhalten. Braucht ein umgebrochener Text
mehr Platz als sein Element, **rückt alles darunter nach unten**: Die
folgenden Zeilen und Elemente werden verschoben, statt überlappt zu werden.
Ein langer Tätigkeitswert (z. B. „Sachbaerbeiterin Erlösmanagement“) nimmt
dabei zwei Zeilen ein und schiebt die Zeile „Personal-Nr.“ sauber nach
unten. Lange Einzelwörter, die in keine Zeile passen, werden hart
umgebrochen.

### Foto-Fenster

Das Element „Foto-Fenster“ legt fest, wo das Passbild erscheint. Der automatische
Zuschnitt richtet sich nach:

- **Augenhöhe** (z. B. 42 %): die Augenlinie landet exakt auf dieser Höhe.
- **Kopfabstand** (z. B. 3 mm): Abstand zwischen Oberkante Kopf und Foto.
- **Gesichtshöhe** (z. B. 70 %): Anteil der Gesichtshöhe an der Foto-Höhe.

Klappt die Augenerkennung nicht (starke Brille, Profil, kein Gesicht), wird ein
sauberer Mittelschnitt erzeugt und die Person in der Statusübersicht mit
**„prüfen“** markiert.

## 4. Mitarbeiter.xlsx – die zwei Formate

Die Arbeitsmappe kann ein oder mehrere Blätter enthalten. **Pro Blatt** wird das
Format automatisch erkannt:

### FLEX (0/1-Spalten)

| Nachname | Vorname | Zugehörigkeit | Personalnummer | Kraftfahrer | Schaffner | Service |
|---|---|---|---|---|---|---|
| Müller | Anna | Verkehr | P1001 | 1 | 0 | 1 |

- Jede Aktivitäts-Spalte enthält **1** (trifft zu) oder **0**.
- Für jede Spalte mit `1` erscheint der **Spaltenname** auf der Rückseite
  (Feld `flex_items`). Eigene Namen und wertbasierte Zuordnungen vergeben Sie
  über Einstellungen → **Berechtigungen**.

### LÄNDERBAHN (Abkürzungen)

| Nachname | Vorname | Zugehörigkeit | Personalnummer | Berechtigung | Weitere |
|---|---|---|---|---|---|
| Müller | Anna | Verkehr | P1001 | KF | DL SL |

- In den Zellen stehen **Abkürzungen** – einzeln (`KF`) oder kombiniert
  (`DL SL`, auch `;`, `,`, `/`, `+` möglich).
- Auf der Rückseite erscheinen die Kürzel selbst (Felder `kuerzel` und
  `kuerzel_klartext`).

### Spaltennamen (tolerant)

Erkannt werden u. a.: `Nachname`, `Name`, `Familienname`, `Vorname`,
`Zugehörigkeit`, `Bereich`, `Abteilung`, `Einsatzort`, `Personalnummer`,
`Pers.-Nr.`, `ID` – unabhängig von Groß/Klein, Umlauten, Leerzeichen und
Unterstrichen. Die Listen sind unter **Einstellungen → Spaltenzuordnung**
frei erweiterbar.

Werden die Spalten nicht erkannt, gilt: Spalte 1 = Nachname, Spalte 2 = Vorname,
Spalte 3 = Zugehörigkeit (mit Warnung im Protokoll).

## 5. Fotos und Dateinamen

- **Formate**: JPG, JPEG, PNG, BMP, WEBP, TIFF, HEIC/HEIF.
- **Benennung**: Nachname und Vorname in irgendeiner Schreibweise, z. B.
  `Müller_Anna.jpg`, `mueller anna.png`, `ANNA-MÜLLER.webp`, `Weiss_Lars.heic`.
- Der Ordner wird (konfigurierbar) auch in Unterordnern durchsucht.
- Mehrere Fotos für eine Person: es gewinnt der beste Treffer (Warnung im Log).
- Fotos ohne Excel-Eintrag erscheinen in der Statusübersicht als
  „Foto ohne Eintrag“.
- Personen ohne Foto erhalten trotzdem eine Karte (ohne Bild) und erscheinen als
  „kein Foto“.

## 6. PDF-Ausgabe

Standardmäßig entstehen zwei Dateien:

- **Front.pdf** – alle Vorderseiten,
- **Back.pdf** – alle Rückseiten.

**Reihenfolge und Seitenzahl sind in beiden identisch** – beide PDFs blattweise
zusammen einlegen ergibt den fertigen Duplex-Druck.

Konfigurierbar unter **Einstellungen → Ausgabe**:

| Option | Beispiele |
|---|---|
| Seitenformat | A4, A5, A6, Kartengröße, eigenes Format (mm) |
| Karten pro Seite | automatisch einpassen oder feste Spalten/Zeilen |
| Rand / Abstand | mm |
| Schnittmarken | an/aus, Länge in mm |
| DPI | 150–600 (Standard 300) |
| Dateinamen | Front.pdf, Back.pdf, Kombiniert.pdf, Status.csv |
| Zielordner | abweichend vom Hauptfenster |
| Einzeldateien | pro Person PDF oder PNG |
| Kombiniertes PDF | Vorder/Hinten abwechselnd |
| Duplexdruck | Rückseite spiegeln (Kante lang) oder drehen (Kante kurz) |

## 7. Statusübersicht und Log

### Statusübersicht

Tabelle im Hauptfenster (Reiter „Statusübersicht“):

- **Foto ja/nein**, **Augen erkannt / prüfen / -**, Bemerkung,
- **Orphans**: Fotos ohne Eintrag in der Mitarbeiter.xlsx,
- **CSV exportieren …** (Semikolon, UTF-8 – öffnet sauber in Excel).

### Protokoll

Reiter „Protokoll“ zeigt alle Meldungen mit Zeitstempel und Stufe
(INFO/WARNING/ERROR). Zusätzlich wird `data\logs\dienstausweis.log` geschrieben
(automatische Rotation, mehrere Sicherungen). **Protokoll exportieren …**
speichert eine Kopie.

Pro Lauf werden protokolliert: Profil/Layout, verarbeitete Personen,
Foto gefunden/nicht gefunden, Augenerkennung ok/fehlgeschlagen, Warnungen,
Fehler und die Self-Test-Ergebnisse.

## 8. Self-Test

Startbar über **„Self-Test …“** oder die Kommandozeile:

```
Dienstausweis-Generator.exe --selftest
```

Der Self-Test erzeugt Testdaten (Fotos in allen Formaten inkl. HEIC, eine
Mitarbeiter.xlsx mit beiden Blättern, ein Beispielprofil) und prüft die gesamte
Kette: Einlesen, Augenerkennung, Zuschnitt, Excel-Parsing (0/1 und
Abkürzungen), Ausweis vorne/hinten, Statusliste, CSV-Export,
Layout speichern/laden, Front.pdf/Back.pdf (gleiche Seitenzahl und Reihenfolge)
und das Logging. Das Ergebnis erscheint als Bericht (bestanden/fehlgeschlagen je
Test) und wird als `data\selftest_report.txt` gespeichert.

## 9. Tipps

- **Einstellungen** werden automatisch gespeichert – auch nach einem Absturz
  bleibt alles erhalten. „Auf Standard zurücksetzen“ setzt alles zurück.
- Die zuletzt verwendeten Pfade und das Profil werden gemerkt.
- Für verschiedene Ausweise einfach mehrere Profile mit eigenen Layouts anlegen.
- Fotos in HEIC (iPhone) können direkt verwendet werden; die Orientierung aus
  den EXIF-Daten wird automatisch berücksichtigt.

## 10. Die Oberfläche anpassen (Farben & Schrift)

Unter **Einstellungen → Allgemein** (Abschnitt „Oberfläche“) lässt sich das
Erscheinungsbild der
gesamten Anwendung gestalten:

- **Voreinstellungen**: *Hell*, *Dunkel* oder *Individuell*.
- **Einzelfarben**: Hintergrund, Karten/Flächen, Marineblau (Panels),
  Akzent (Aktionen), Text, gedämpfter Text, Eingabefelder, Rahmen und
  Konsolenfläche – jeweils über den Farbwähler.
- **Schriftgröße**: 7–24 Punkt für alle Bedienelemente.

Jede Änderung wirkt **sofort in allen Fenstern** (Hauptfenster,
Layout-Konfigurator, Dialoge) und wird automatisch gespeichert. Der Abschnitt
„Oberfläche“ bietet zusätzlich „Auf Schema-Hell zurücksetzen“, und der globale
Knopf „Auf Standard zurücksetzen“ stellt auch die Farben zurück.

## 11. Vorschau und manuelle Zuschnittkorrektur

Ein **Klick auf eine Zeile in der Statusübersicht** öffnet die Vorschau:

- **Quellfoto** – das Originalbild wie im Input-Ordner.
- **Zuschnitt** – das bereits auf Ausweisformat zugeschnittene Foto.
- **Ausweis-Vorderseite** – die fertig gerenderte Karte mit dem Foto.

Passt der Zuschnitt nicht (z. B. Person zu weit oben, zu groß), lässt er
sich direkt darunter **manuell nachkorrigieren**:

| Regler | Wirkung |
|---|---|
| Verschieben X (%) | Ausschnitt nach rechts/links verschieben |
| Verschieben Y (%) | Ausschnitt nach unten/unten verschieben |
| Zoom (%) | größer = näher heran (Person wird größer) |

- **Neu berechnen** zeigt die Wirkung sofort an (Vorschau bleibt offen).
- **Zurücksetzen** stellt den automatischen Zuschnitt wieder her.
- **Korrektur speichern** merkt die Werte für dieses Foto – sie werden ab
  dem **nächsten Generieren** automatisch auf alle Karten dieses Fotos
  angewendet. Die Korrektur gilt pro Fotodatei (unabhängig von der Person).

## 12. Bedienungshilfen

- **Abbrechen**: Während ein Lauf läuft, unterbricht die Schaltfläche
  „Abbrechen“ (oder die Taste **Esc**) die Verarbeitung sauber – es werden
  keine halbfertigen Dateien geschrieben. Die Statuszeile zeigt die
  geschätzte Restzeit.
- **Tastatur**: **F5** oder **Enter** startet das Generieren (außer in
  Eingabefeldern), **Esc** bricht ab.
- **Menüleiste**: Datei (Generieren, Profil importieren/exportieren,
  Beenden), Bearbeiten (Einstellungen), Extras (Layout-Konfigurator,
  Self-Test, Ausgabeordner öffnen), Hilfe (Über).
- **Ausgabeordner öffnen**: Im Ergebnisbereich öffnet die Schaltfläche
  „Ausgabeordner öffnen“ den Ordner mit Front.pdf, Back.pdf und der
  Status-CSV direkt im Explorer.
- **Fenster merken**: Größe und Position des Fensters werden beim
  Beenden gespeichert und beim nächsten Start wiederhergestellt.
- **Tooltips**: kurze Hinfahren mit der Maus über Schaltflächen zeigt
  eine kurze Beschreibung.

## 13. Fehlerbehebung

Typische Probleme und Lösungen – vom SmartScreen-Hinweis beim ersten Start
über Schreibrechte im Ausgabeordner bis zur Fotozuordnung – stehen im
eigenen Kapitel [TROUBLESHOOTING.md](TROUBLESHOOTING.md).
