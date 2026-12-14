# Troubleshooting – Dienstausweis-Generator

Häufige Probleme und ihre Lösungen. Das Protokoll der Anwendung liegt unter
`data/logs/dienstausweis.log` (neben der EXE) und ist der beste Anhaltspunkt –
es enthält bewusst keine Namen oder Dateipfade (Datenschutz).

## „Windows hat Ihren PC geschützt“ (SmartScreen/Defender)

Beim **ersten Start** einer frisch heruntergeladenen EXE zeigt Windows den
SmartScreen-Hinweis – das ist kein Virenalarm, sondern der übliche Schutz für
Dateien aus dem Internet ohne Signaturzertifikat:

1. **„Weitere Informationen“** anklicken.
2. Unten **„Trotzdem ausführen“** wählen.

Alternative: Rechtsklick auf die EXE → **Eigenschaften** → unten bei
„Sperren“ das Kästchen **„Zulassen“** aktivieren → OK.

Warum erscheint der Hinweis? Die EXE ist nicht mit einem Code-Signing-
Zertifikat signiert (das wäre ein kostenpflichtiges Zertifikat pro Jahr).
Virenscanner melden PyInstaller-Programme gelegentlich **falsch positiv**,
weil Pakete wie dieses und viele andere Werkzeuge denselben Bündel-Mechanismus
verwenden. Im Zweifel: Self-Test starten (`--selftest` oder Extras → Self-Test)
– er prüft die gesamte Kette mit Testdaten.

## „VCRUNTIME140.dll fehlt“ oder ähnliche Laufzeitfehler

Die EXE ist als einzelne Datei gebaut und benötigt in der Regel **keine**
zusätzliche Installation. Sollte Windows trotzdem eine Laufzeit-DLL vermissen:

1. „Microsoft Visual C++ Redistributable (x64)“ installieren
   (kostenlos von Microsoft).
2. Die EXE von einem lokalen Ordner starten (nicht aus dem ZIP heraus –
   erst entpacken!).

## „Zugriff verweigert“ / keine Dateien im Ausgabeordner

Typische Ursachen:

- **Ordner ohne Schreibrechte**: z. B. `C:\Programme`, Netzlaufwerke ohne
  Schreibrechte oder freigegebene Ordner. → Ausgabe-Ordner auf eine lokale
  Festplatte unter `C:\Benutzer\<Name>\…` legen.
- **OneDrive/Desktop-Synchronisierung**: der Ordner ist gerade gesperrt.
  → Anwendung schließen, Ordner lokal ablegen, Lauf wiederholen.
- **Datei noch geöffnet**: `Front.pdf`/`Back.pdf` im PDF-Viewer geöffnet und
  dort gesperrt. → Viewer schließen und erneut generieren.
- Der Self-Test prüft das Schreiben im Datenordner und meldet Probleme direkt.

## Fotos werden nicht erkannt / Personen ohne Karte

- Statusübersicht prüfen: „ohne Foto“ bedeutet, dass kein Dateiname zur
  Person passt (Namensformat siehe Benutzerhandbuch), „prüfen“ bedeutet,
  dass automatisch zugeschnitten wurde und ein Blick auf das Ergebnis genügt.
- **Vorschau öffnen** (Klick auf die Statuszeile) und den Zuschnitt
  bei Bedarf manuell nachkorrigieren.
- Dateinamen-Varianten mit Umlauten/ß, Trennzeichen und Reihenfolge werden
  automatisch erkannt; sehr exotische Sonderzeichen helfen manchmal
  einfache Dateinamen wie `MUSTERMANN MAX.jpg`.

## Die Anwendung reagiert nicht

Der Lauf läuft in einem Hintergrund-Thread – große Mengen (200+ Fotos)
brauchen Zeit (Fortschritt + Restzeit sind sichtbar). Mit **Esc** oder
**„Abbrechen“** lässt sich der Lauf sauber beenden; es entstehen keine
halbfertigen Dateien. Hilft das nicht: Protokolldatei prüfen und den
Self-Test (`--selftest`) ausführen.

## PDF/CSV sieht anders aus als erwartet

Die Ausgabe ist seit v1.0.0 inhaltlich unverändert (Tests sichern das ab).
Einstellungen unter „Einstellungen → Ausgabe“ prüfen (Seitenformat,
Karten pro Seite, Ränder, Duplex, Schnittmarken, DPI). Ein Vergleich mit
einem früheren Release ist jederzeit möglich – beide erzeugen bei gleichen
Einstellungen identische Ergebnisse.

## Weitere Hilfe

- **Self-Test** (Extras → Self-Test oder `--selftest`): 25 Funktionstests
  mit erzeugten Testdaten – inkl. Schreibrechten, Formaten, Erkennung, PDF.
- **Protokoll exportieren**: im Reiter „Protokoll“ – für Rückfragen.
- [Benutzerhandbuch](BENUTZERHANDBUCH.md) · [Technik](TECHNIK.md)
