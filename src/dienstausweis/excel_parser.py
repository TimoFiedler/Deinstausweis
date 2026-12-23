"""Parser für die Mitarbeiter.xlsx.

Zwei Varianten werden automatisch erkannt (pro Blatt):
- FLEX:         Tätigkeiten/Zugehörigkeiten sind mit 0/1 belegt.
                1 = trifft zu -> wird auf der Rückseite angezeigt.
- LÄNDERBAHN:   In den Zellen stehen Abkürzungen (einzeln oder kombiniert).

Spaltennamen werden tolerant erkannt (Groß/Klein, Umlaute, Leerzeichen,
Unterstriche) und sind in den Einstellungen konfigurierbar.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from openpyxl import load_workbook

from .models import Person

# Zeichen, an denen Zellinhalte in mehrere Abkürzungen zerlegt werden
_SPLIT_RE = re.compile(r"[;,\s/+|&]+")

# Werte, die in FLEX-Spalten vorkommen können
_FALSY = {"", "0", "0.0", "false", "falsch", "nein", "n", "-", "off", "nicht gesetzt"}
_TRUTHY = {"1", "1.0", "true", "wahr", "ja", "j", "x", "+", "yes", "on",
           "✓", "☑", "gekreuzt", "gesetzt"}


def norm_key(value) -> str:
    """Normalisiert einen Spaltennamen: klein, Umlaute transliteriert, nur a-z0-9."""
    s = str(value or "").strip().lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]", "", s)


def _cell_str(value) -> str:
    """Zellwert als sauberer String (ohne .0 bei ganzen Zahlen)."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _is_truthy(value) -> bool:
    return _cell_str(value).lower() in _TRUTHY


def _is_boolish(value) -> bool:
    v = _cell_str(value).lower()
    return v in _TRUTHY or v in _FALSY


def _split_werte(text) -> set[str]:
    """Kommagetrennte Wertelisten ('1, x, ja') in normalisierte Mengen."""
    return {w.strip().casefold() for w in _SPLIT_RE.split(str(text or "")) if w.strip()}


def _suche_extras(extras: dict, spalte: str) -> str:
    """Extras-Wert zur Spalte – Groß/Kleinschreibung egal, dann normalisiert."""
    if spalte in extras:
        return str(extras[spalte])
    ziel = spalte.strip().casefold()
    for key, wert in extras.items():
        if str(key).strip().casefold() == ziel:
            return str(wert)
    ziel_norm = norm_key(spalte)
    if ziel_norm:
        for key, wert in extras.items():
            if norm_key(key) == ziel_norm:
                return str(wert)
    return ""


def wert_ist_gesetzt(wert, eintrag: dict) -> bool:
    """Entscheidet, ob ein Zellwert die Berechtigung „gesetzt“ bedeutet.

    Vorrang: „nicht_gesetzt“-Liste, dann die „gesetzt“-Liste (beide
    kommagetrennt), sonst die Standard-Wertemenge (1/wahr/x/ja …).
    """
    text = ("" if wert is None else str(wert)).strip().casefold()
    nicht = _split_werte(eintrag.get("nicht_gesetzt", ""))
    if text and text in nicht:
        return False
    gesetzt = _split_werte(eintrag.get("gesetzt", ""))
    if gesetzt:
        return text in gesetzt
    return _is_truthy(text)


def wende_berechtigungen_an(person: Person, mapping) -> None:
    """Wendet die Zuordnungstabelle 'Berechtigungen' auf eine Person an.

    Pro Eintrag {'name', 'spalte', 'gesetzt', 'nicht_gesetzt'} entscheidet
    der Wert der genannten Excel-Spalte, ob die Berechtigung gesetzt ist:
    - 'nicht_gesetzt'-Werte schließen aus (höchste Priorität),
    - sonst gilt 'gesetzt' (kommagetrennte Werteliste; leer = Standard
      1/wahr/x/ja …),
    - ist die Spalte leer/fehlend, gilt die Berechtigung als nicht gesetzt.

    Das Ergebnis wird eindeutig als boolescher Wert in
    ``person.berechtigungen`` abgelegt; die zutreffenden stehen zusätzlich in
    ``person.berechtigungen_liste`` (Feld ``berechtigungen_liste``). Für bestehende Layouts bleiben gesetzte
    Berechtigungen zusätzlich in ``flex_items`` und unter ``extras.<Name>`` als
    ``1``/``0`` verfügbar.
    """
    person.berechtigungen_liste = []
    for eintrag in mapping or []:
        name = str(eintrag.get("name", "") or "").strip()
        spalte = str(eintrag.get("spalte", "") or "").strip()
        if not name or not spalte:
            continue
        wert = _suche_extras(person.extras, spalte)
        ist_gesetzt = wert_ist_gesetzt(wert, eintrag)
        if ist_gesetzt:
            # Feld „berechtigungen_liste“: nur Zutreffendes, in Tabellenreihenfolge;
            # der Text auf der Karte darf vom Namen abweichen (Schlüssel „anzeige“).
            person.berechtigungen_liste.append(
                str(eintrag.get("anzeige", "") or "").strip() or name)

        for existing_name in list(person.berechtigungen):
            if str(existing_name).strip().casefold() == name.casefold():
                del person.berechtigungen[existing_name]
        person.berechtigungen[name] = ist_gesetzt

        # Kompatibilität mit Layouts, die Berechtigungen bisher über eine
        # Listenmitgliedschaft oder eine gleichnamige Extras-Spalte auswerten.
        person.flex_items[:] = [
            item for item in person.flex_items
            if str(item).strip().casefold() != name.casefold()
        ]
        if ist_gesetzt:
            person.flex_items.append(name)
        if name not in person.extras:
            person.extras[name] = "1" if ist_gesetzt else "0"


def spalte_index(kopf, name: str) -> int | None:
    """Spaltenindex in der Kopfzeile – Schreibweise tolerant (wie der Parser)."""
    name = (name or "").strip()
    if not name:
        return None
    kopf = [str(k) for k in kopf]
    for i, k in enumerate(kopf):
        if k.strip() == name:
            return i
    ziel = name.casefold()
    for i, k in enumerate(kopf):
        if k.strip().casefold() == ziel:
            return i
    ziel_norm = norm_key(name)
    if ziel_norm:
        for i, k in enumerate(kopf):
            if norm_key(k) == ziel_norm:
                return i
    return None


def eindeutige_kopfzeile(kopf) -> list[str]:
    """Macht gleichnamige Spalten unterscheidbar: ``ja``, ``ja (2)``, ``ja (3)`` …

    Die erste Spalte behält ihren Namen (bestehende Zuordnungen bleiben gültig),
    jede weitere gleichnamige bekommt ihre laufende Nummer. Nur so lässt sich
    jede einzelne Spalte einer Berechtigung zuordnen – und die Werte
    überschreiben sich in ``person.extras`` nicht gegenseitig.
    """
    gesehen: dict[str, int] = {}
    ergebnis: list[str] = []
    belegt = {str(k).strip().casefold() for k in kopf if str(k).strip()}
    for k in kopf:
        name = str(k).strip()
        if not name:
            ergebnis.append(name)
            continue
        key = name.casefold()
        gesehen[key] = gesehen.get(key, 0) + 1
        nr = gesehen[key]
        if nr > 1:
            kandidat = f"{name} ({nr})"
            while kandidat.casefold() in belegt:
                nr += 1
                kandidat = f"{name} ({nr})"
            belegt.add(kandidat.casefold())
            name = kandidat
        ergebnis.append(name)
    return ergebnis


def spaltenwerte(zeilen, idx: int) -> list[tuple[str, int]]:
    """Vorkommende Werte einer Spalte: (Wert, Anzahl), häufigste zuerst."""
    zaehler: dict[str, int] = {}
    for reihe in zeilen:
        if 0 <= idx < len(reihe):
            wert = str(reihe[idx] or "").strip()
            zaehler[wert] = zaehler.get(wert, 0) + 1
    return sorted(zaehler.items(), key=lambda kv: (-kv[1], kv[0].casefold()))


# Excel meldet auch nur *formatierte* Zellen als benutzt – eine einzige davon am
# Blattende bedeutet Millionen leerer Zeilen mit 16.384 Spalten. Deshalb wird
# begrenzt und gestreamt gelesen.
MAX_SPALTEN = 512
MAX_LEERZEILEN = 5000


def _zeilen_mit_inhalt(ws):
    """Liefert nur Zeilen mit Inhalt, leere Spalten am Ende abgeschnitten."""
    breite = min(ws.max_column or MAX_SPALTEN, MAX_SPALTEN)
    leer = 0
    for row in ws.iter_rows(values_only=True, max_col=breite):
        ende = len(row)
        while ende and (row[ende - 1] is None or not _cell_str(row[ende - 1])):
            ende -= 1
        if not ende:
            leer += 1
            if leer >= MAX_LEERZEILEN:
                return
            continue
        leer = 0
        yield tuple(row[:ende])


def _lies_blatt(ws) -> list[tuple]:
    """Alle Zeilen mit Inhalt, auf die tatsächlich belegte Breite aufgefüllt."""
    rows = list(_zeilen_mit_inhalt(ws))
    breite = max(map(len, rows), default=0)
    return [row + (None,) * (breite - len(row)) for row in rows]


def lese_vorschau(pfad: str | Path, max_zeilen: int = 500):
    """Excel-Datei für die Live-Vorschau: [(Blattname, Kopf, Zeilen), …].

    Die Kopfzeile wird wie im Parser gesucht (erste Zeile mit erkannten
    Feldern), die Zellen als Text geliefert. ``max_zeilen`` begrenzt die
    Anzeige je Blatt.
    """
    path = Path(pfad)
    if not path.is_file():
        raise FileNotFoundError(f"Mitarbeiter-Datei nicht gefunden: {path}")
    synonyms = {
        "nachname": ["nachname", "name", "familienname"],
        "vorname": ["vorname", "firstname"],
        "zugehoerigkeit": ["zugehoerigkeit", "bereich", "abteilung", "einsatzort"],
        "personalnummer": ["personalnummer", "persnr", "id", "nummer"],
    }
    wb = load_workbook(str(path), data_only=True, read_only=True)
    blaetter: list[tuple[str, list[str], list[list[str]]]] = []
    try:
        for ws in wb.worksheets:
            rows = _lies_blatt(ws)
            if not rows:
                continue
            header_idx, best = 0, 0
            for i, row in enumerate(rows[:5]):
                hits = len(_match_columns([_cell_str(c) for c in row], synonyms))
                if hits > best:
                    best, header_idx = hits, i
            kopf = eindeutige_kopfzeile([_cell_str(c) for c in rows[header_idx]])
            zeilen = [[_cell_str(c) for c in r] for r in rows[header_idx + 1:]]
            blaetter.append((ws.title, kopf, zeilen[:max_zeilen]))
    finally:
        wb.close()
    return blaetter


def _row_value(row: tuple, cols: dict[str, int], key: str) -> str:
    """Zellwert einer Personenspalte; fehlende Spalten liefern "" (kein KeyError)."""
    idx = cols.get(key)
    return _cell_str(row[idx]) if idx is not None and idx < len(row) else ""


@dataclass
class SheetData:
    """Ein gelesenes Blatt mit erkanntem Format und aufbereiteten Personen."""

    name: str
    format: str                      # flex | laenderbahn
    headers: list[str] = field(default_factory=list)
    persons: list[Person] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class ParsedWorkbook:
    sheets: list[SheetData] = field(default_factory=list)

    def pick(self, prefer: str = "auto") -> SheetData | None:
        """Wählt das passende Blatt für die gewünschte Rückseiten-Art."""
        if not self.sheets:
            return None
        prefer = (prefer or "auto").lower()
        if prefer in ("flex", "laenderbahn"):
            for sheet in self.sheets:
                if sheet.format == prefer:
                    return sheet
            # Blattname als Indiz (z. B. "FLEX", "Länderbahn")
            for sheet in self.sheets:
                if prefer in norm_key(sheet.name):
                    return sheet
        return self.sheets[0]


# ---------------------------------------------------------------------------
# Spaltenerkennung
# ---------------------------------------------------------------------------

def _match_columns(headers: list[str], synonyms: dict[str, list[str]]) -> dict[str, int]:
    """Ordnet logische Felder (nachname, ...) auf Spaltenindizes zu."""
    norm_headers = [norm_key(h) for h in headers]
    mapping: dict[str, int] = {}
    used: set[int] = set()

    for field_name, syn_list in synonyms.items():
        wanted = {norm_key(s) for s in syn_list if norm_key(s)}
        for idx, nh in enumerate(norm_headers):
            if idx in used or not nh:
                continue
            if nh in wanted:
                mapping[field_name] = idx
                used.add(idx)
                break
        else:
            # Teil-Übereinstimmung (z. B. "nameundvorname" enthält "name")
            for idx, nh in enumerate(norm_headers):
                if idx in used or not nh:
                    continue
                if any(nh.startswith(w) or w in nh for w in wanted if len(w) >= 4):
                    mapping[field_name] = idx
                    used.add(idx)
                    break
    return mapping


def workbook_headers(
    path: str | Path,
    synonyms: dict[str, list[str]] | None = None,
) -> list[str]:
    """Liefert die Spaltenköpfe der erkannten Kopfzeile aller Arbeitsblätter."""
    path = Path(path)
    if not path.is_file():
        return []
    synonyms = synonyms or {
        "nachname": ["nachname", "name", "familienname"],
        "vorname": ["vorname", "firstname"],
        "zugehoerigkeit": ["zugehoerigkeit", "bereich", "abteilung", "einsatzort"],
        "personalnummer": ["personalnummer", "persnr", "id", "nummer"],
    }

    wb = load_workbook(str(path), data_only=True, read_only=True)
    headers: list[str] = []
    seen: set[str] = set()
    try:
        for ws in wb.worksheets:
            candidates: list[tuple[int, list[str]]] = []
            for row in _zeilen_mit_inhalt(ws):
                values = [_cell_str(cell) for cell in row]
                candidates.append((len(_match_columns(values, synonyms)), values))
                if len(candidates) == 5:
                    break
            if not candidates:
                continue
            hits, header = max(candidates, key=lambda item: item[0])
            if hits == 0:
                header = candidates[0][1]
            for value in eindeutige_kopfzeile(header):
                key = value.strip().casefold()
                if key and key not in seen:
                    headers.append(value.strip())
                    seen.add(key)
    finally:
        wb.close()
    return headers


def _detect_format(rows: list[tuple], person_cols: set[int]) -> tuple[str, str]:
    """Erkennt 'flex' oder 'laenderbahn' anhand der Datenzellen."""
    boolish = 0
    textish = 0
    for row in rows[:200]:
        for idx, value in enumerate(row):
            if idx in person_cols:
                continue
            if value is None or _cell_str(value) == "":
                continue
            if _is_boolish(value):
                boolish += 1
            else:
                textish += 1
    if boolish == 0 and textish == 0:
        return "flex", "Keine Aktivitätsdaten gefunden – Standard FLEX angenommen."
    if boolish >= textish:
        return "flex", ""
    return "laenderbahn", ""


# ---------------------------------------------------------------------------
# Haupteinstieg
# ---------------------------------------------------------------------------

def parse_workbook(path: str | Path, settings=None) -> ParsedWorkbook:
    """Liest die Mitarbeiter.xlsx und liefert pro Blatt aufbereitete Personen."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Mitarbeiter-Datei nicht gefunden: {path}")

    synonyms = (
        settings.column_synonyms
        if settings is not None
        else {
            "nachname": ["nachname", "name", "familienname"],
            "vorname": ["vorname", "firstname"],
            "zugehoerigkeit": ["zugehoerigkeit", "bereich", "abteilung", "einsatzort"],
            "personalnummer": ["personalnummer", "persnr", "id", "nummer"],
        }
    )
    zuordnung = list(getattr(settings, "berechtigungen", []) or []) if settings is not None else []

    wb = load_workbook(str(path), data_only=True, read_only=True)
    result = ParsedWorkbook()

    try:
        for ws in wb.worksheets:
            sheet_warnings: list[str] = []
            if getattr(ws, "sheet_state", "visible") != "visible":
                sheet_warnings.append(
                    f"Blatt '{ws.title}' ist ausgeblendet – wird trotzdem verwendet.")
            rows = _lies_blatt(ws)
            if not rows:
                continue

            # Kopfzeile suchen: erste Zeile mit mindestens zwei erkannten Feldern
            header_idx = 0
            best_hits = 0
            for i, row in enumerate(rows[:5]):
                mapping = _match_columns([_cell_str(c) for c in row], synonyms)
                if len(mapping) > best_hits:
                    best_hits = len(mapping)
                    header_idx = i
            roh_headers = [_cell_str(c) for c in rows[header_idx]]
            data_rows = rows[header_idx + 1:]
            if not data_rows:
                continue

            person_cols_map = _match_columns(roh_headers, synonyms)
            headers = eindeutige_kopfzeile(roh_headers)
            warnings: list[str] = list(sheet_warnings)
            if "nachname" not in person_cols_map:
                # Fallback: 1. Spalte = Nachname, 2. = Vorname
                warnings.append(
                    f"Blatt '{ws.title}': Spalten nicht erkannt – "
                    "Positionen 1/2/3 als Nachname/Vorname/Zugehörigkeit angenommen."
                )
                person_cols_map = {"nachname": 0, "vorname": 1, "zugehoerigkeit": 2}
            person_cols = set(person_cols_map.values())

            for eintrag in zuordnung:
                name = str(eintrag.get("name", "") or "").strip()
                spalte = str(eintrag.get("spalte", "") or "").strip()
                if name and spalte and spalte_index(headers, spalte) is None:
                    warnings.append(
                        f"Blatt '{ws.title}': Berechtigung '{name}' – Spalte '{spalte}' fehlt, "
                        "die Kreuze bleiben leer. Einstellungen → Berechtigungen prüfen.")

            sheet_format, fmt_msg = _detect_format(data_rows, person_cols)
            if fmt_msg:
                warnings.append(f"Blatt '{ws.title}': {fmt_msg}")
            # Blattname als harter Hinweis
            name_norm = norm_key(ws.title)
            if "flex" in name_norm:
                sheet_format = "flex"
            elif "landerbahn" in name_norm or "lander" in name_norm:
                sheet_format = "laenderbahn"

            persons: list[Person] = []
            flex_unknown: dict[str, int] = {}   # Spalte -> erste auffällige Zeile
            for row_no, row in enumerate(data_rows, start=header_idx + 2):
                nachname = _row_value(row, person_cols_map, "nachname")
                vorname = _row_value(row, person_cols_map, "vorname")
                if not nachname and not vorname:
                    continue

                person = Person(
                    nachname=nachname,
                    vorname=vorname,
                    zugehoerigkeit=_row_value(row, person_cols_map, "zugehoerigkeit"),
                    personalnummer=_row_value(row, person_cols_map, "personalnummer"),
                    sheet=ws.title,
                    row=row_no,
                )

                for idx, value in enumerate(row):
                    if idx >= len(headers):
                        continue
                    header = headers[idx] or f"Spalte{idx + 1}"
                    cell = _cell_str(value)
                    if cell:
                        # Berechtigungen dürfen auch aus einem der als
                        # Personenfelder erkannten Excel-Felder stammen.
                        person.extras[header] = cell
                    if idx in person_cols or not cell:
                        continue
                    if sheet_format == "flex":
                        if _is_truthy(value):
                            person.flex_items.append(str(header))
                        elif not _is_boolish(value) and header not in flex_unknown:
                            flex_unknown[header] = row_no
                    else:
                        for token in _SPLIT_RE.split(cell):
                            token = token.strip()
                            if not token:
                                continue
                            person.kuerzel.append(token)
                            # Abkürzungs-Auflösung entfällt (entfernt): ohne
                            # Zuordnung ist der Klartext die Abkürzung selbst.
                            person.kuerzel_klartext.append(token)

                # Berechtigungs-Zuordnungstabelle (Einstellungen) anwenden
                if zuordnung:
                    wende_berechtigungen_an(person, zuordnung)

                persons.append(person)

            for header, row_no in flex_unknown.items():
                warnings.append(
                    f"Blatt '{ws.title}', Zeile {row_no}: Spalte '{header}' enthält Werte "
                    "außerhalb 0/1 bzw. WAHR/FALSCH – sie werden für die Rückseite ignoriert.")

            result.sheets.append(
                SheetData(
                    name=ws.title,
                    format=sheet_format,
                    headers=headers,
                    persons=persons,
                    warnings=warnings,
                )
            )
    finally:
        wb.close()

    return result
