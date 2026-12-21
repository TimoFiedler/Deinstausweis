# Befund vor den Änderungen (21.12.2026)

Ausgangsstand: `arena/29282b90-deinstausweis` (v1.10.1, `301a764`). Dieser Stand
enthält `main` vollständig und ist sechs Commits weiter.

## 1. Einstellungen frieren ein bzw. stürzen ab
- `excel_parser.py`: `lese_vorschau`, `workbook_headers`, `parse_workbook` lesen den
  gesamten „benutzten Bereich“ inklusive nur formatierter Zellen. Eine Formatierung
  in XFD1048576 blockierte den Dialog im Test länger als 60 s.
- `gui/dialogs.py`: Die Vorschau wird synchron im Konstruktor geladen und bei jeder
  Auswahl erneut geöffnet (`_excel_spalten`).
- `settings.py`: Falsche Typen (`berechtigungen: null`, `page_custom_mm: []`,
  `column_synonyms: null`, `font_size: "abc"`) brechen den Aufbau des Dialogs ab.
- `gui/dialogs.py`: „Auf Standard zurücksetzen“ ruft danach `close()` auf und
  schreibt die alten Feldwerte wieder zurück.

## 2. Abstände im Konfigurator
- `gui/configurator.py`: Alle Kartenoptionen stehen in einer Zeile. Benötigt werden
  1931 px Breite, vorhanden sind 1240 px; „Speichern“ und „Schließen“ sind unsichtbar.
- `gui/theme.py`: Große, verstreut fest codierte Innenabstände (Schaltflächen 12/8,
  Felder 10/8, Tabellenzeilen 30 px).

## 3. UI
- Einstellungen: Seite „Berechtigungen“ braucht 1645×888 px bei 659×632 px Platz;
  die untere Leiste mit „Schließen“ verschwindet.
- Hauptfenster: dreizeiliger Titel, drei Statusanzeigen, fünf Profil-Schaltflächen.

## 4. Fenster-Management
- Kein `transient`/`grab`/Einzelinstanz: Dialoge lassen sich mehrfach öffnen und
  überschreiben sich beim Schließen gegenseitig.
- Konfigurator ohne `on_saved`: Layout-Liste im Hauptfenster bleibt veraltet.
- Layout-Wechsel und Undo übertragen Foto-Werte des vorherigen Zustands
  (`_sync_card_widgets` löst die Eingabe-Callbacks aus).
- Gespeicherte Fensterposition wird ungeprüft übernommen (auch minimiert: −32000).
- Mausrad in Dialogen scrollt das Hauptfenster (`bind_all`).

## 5. Berechtigungen
- Desktop-App: Lesen (Fotos, Excel) und Schreiben (`data/`, Ausgabeordner). Keine
  Admin-Rechte, kein Netzwerk; das EXE-Manifest (`asInvoker`) passt.
- Schreibfehler (PDF noch geöffnet, Ordner schreibgeschützt) werden beim Export
  teils gar nicht, teils nur als Rohfehler gemeldet.
- `ci.yml` hat keinen `permissions`-Block (nur Lesen nötig).
- Ausweis-Berechtigungen: Fehlt die zugeordnete Excel-Spalte, bleiben die Kreuze
  ohne Hinweis leer.
