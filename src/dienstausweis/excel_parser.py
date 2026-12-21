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


def wende_berechtigungen_an(person: Person, mapping) -> None:
    """Wertet die Einstellungs-Zuordnung Excel-Spalte → Berechtigung aus.

    Pro Eintrag ``{'name', 'spalte', 'gesetzt', 'nicht_gesetzt'}`` entscheidet
    der Zellwert der genannten Excel-Spalte über die Berechtigung. Werte aus
    ``nicht_gesetzt`` haben Vorrang; eine leere ``gesetzt``-Liste verwendet
    die üblichen Wahrheitswerte (1/wahr/x/ja …). Leere oder fehlende Zellen
    gelten als nicht gesetzt.

    Das Ergebnis liegt eindeutig in ``person.berechtigungen``. Zusätzlich
    bleiben ``flex_items`` und ``extras.<Name>`` als Kompatibilitätsspiegel
    für ältere Layouts erhalten.
    """
    for eintrag in mapping or []:
        name = str(eintrag.get("name", "") or "").strip()
        spalte = str(eintrag.get("spalte", "") or "").strip()
        if not name or not spalte:
            continue
        wert = _suche_extras(person.extras, spalte).strip().casefold()
        gesetzt = _split_werte(eintrag.get("gesetzt", ""))
        nicht = _split_werte(eintrag.get("nicht_gesetzt", ""))
        if wert and wert in nicht:
            ist_gesetzt = False
        elif gesetzt:
            ist_gesetzt = wert in gesetzt
        else:
            ist_gesetzt = _is_truthy(wert)

        for existing_name in list(person.berechtigungen):
            if str(existing_name).strip().casefold() == name.casefold():
                del person.berechtigungen[existing_name]
        person.berechtigungen[name] = ist_gesetzt

        # Ältere Layouts verknüpfen Kreuze über flex_items/Extras.
        person.flex_items[:] = [
            item for item in person.flex_items
            if str(item).strip().casefold() != name.casefold()
        ]
        if ist_gesetzt:
            person.flex_items.append(name)
        if name not in person.extras:
            person.extras[name] = "1" if ist_gesetzt else "0"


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
    """Liefert die erkannten Spaltenköpfe aller Arbeitsblätter.

    Wie beim Parser wird unter den ersten fünf Zeilen die Kopfzeile mit den
    meisten erkannten Personenspalten gewählt. Das hält die Auswahllisten in
    Einstellungen und Layout-Konfigurator mit dem tatsächlichen Import in
    Einklang (auch bei Titelzeilen und mehreren Blättern).
    """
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
            kandidaten: list[tuple[int, list[str]]] = []
            for row in ws.iter_rows(values_only=True):
                values = [_cell_str(cell) for cell in row]
                if any(values):
                    kandidaten.append((len(_match_columns(values, synonyms)), values))
                    if len(kandidaten) == 5:
                        break
            if not kandidaten:
                continue
            # max() nimmt bei Gleichstand den ersten Eintrag – dieselbe
            # Reihenfolge wie die Erkennung im Parser.
            treffer, kopfzeile = max(kandidaten, key=lambda item: item[0])
            if treffer == 0:
                kopfzeile = kandidaten[0][1]
            for value in kopfzeile:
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
    flex_labels = settings.flex_labels if settings is not None else {}
    abbr_labels = settings.abbr_labels if settings is not None else {}
    zuordnung = list(getattr(settings, "berechtigungen", []) or []) if settings is not None else []

    wb = load_workbook(str(path), data_only=True, read_only=True)
    result = ParsedWorkbook()

    try:
        for ws in wb.worksheets:
            sheet_warnings: list[str] = []
            if getattr(ws, "sheet_state", "visible") != "visible":
                sheet_warnings.append(
                    f"Blatt '{ws.title}' ist ausgeblendet – wird trotzdem verwendet.")
            rows_raw = [tuple(r) for r in ws.iter_rows(values_only=True)]
            rows = [r for r in rows_raw if any(_cell_str(c) for c in r)]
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
            headers = [_cell_str(c) for c in rows[header_idx]]
            data_rows = rows[header_idx + 1:]
            if not data_rows:
                continue

            person_cols_map = _match_columns(headers, synonyms)
            warnings: list[str] = list(sheet_warnings)
            if "nachname" not in person_cols_map:
                # Fallback: 1. Spalte = Nachname, 2. = Vorname
                warnings.append(
                    f"Blatt '{ws.title}': Spalten nicht erkannt – "
                    "Positionen 1/2/3 als Nachname/Vorname/Zugehörigkeit angenommen."
                )
                person_cols_map = {"nachname": 0, "vorname": 1, "zugehoerigkeit": 2}
            person_cols = set(person_cols_map.values())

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
                        # Auch erkannte Personenfelder aufbewahren. Eine
                        # Berechtigung darf ausdrücklich aus jeder Excel-Spalte
                        # stammen, nicht nur aus Zusatzspalten.
                        person.extras[header] = cell
                    if idx in person_cols or not cell:
                        continue
                    if sheet_format == "flex":
                        if _is_truthy(value):
                            label = flex_labels.get(header) or flex_labels.get(norm_key(header)) or header
                            person.flex_items.append(str(label))
                        elif not _is_boolish(value) and header not in flex_unknown:
                            flex_unknown[header] = row_no
                    else:
                        for token in _SPLIT_RE.split(cell):
                            token = token.strip()
                            if not token:
                                continue
                            person.kuerzel.append(token)
                            person.kuerzel_klartext.append(
                                abbr_labels.get(token.upper(), token)
                            )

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
