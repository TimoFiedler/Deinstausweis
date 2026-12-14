"""Globale Anwendungseinstellungen (JSON neben der EXE, automatisch gespeichert).

Alles ist änderbar: Spaltennamen-Synonyme, 0/1 -> Tätigkeit, Abkürzung ->
Klartext, Ausgabeoptionen, Pfade. "reset_to_defaults" stellt alles zurück.
"""

from __future__ import annotations

import copy
import json
import threading
from pathlib import Path
from typing import Any

from . import paths

SETTINGS_VERSION = 1

# Synonyme für die Spaltenerkennung in der Mitarbeiter.xlsx (normalisiert:
# klein, Umlaute transliteriert, nur a-z0-9 – siehe excel_parser.norm_key).
DEFAULT_COLUMN_SYNONYMS: dict[str, list[str]] = {
    "nachname": ["nachname", "name", "familienname", "familienname", "lastname", "surname"],
    "vorname": ["vorname", "firstname", "givenname"],
    "zugehoerigkeit": [
        "zugehoerigkeit", "zugehoerigkeit", "zugehoerigkeit", "bereich", "abteilung",
        "einsatzort", "disziplin", "standort", "unternehmen", "firma", "zuordnung",
        "organisation", "org", "team",
    ],
    "personalnummer": [
        "personalnummer", "persnr", "personalnr", "mitarbeiternummer", "mitarbeiterid",
        "id", "nummer", "persnummer", "employeenumber",
    ],
}

# FLEX: Spaltenname -> Anzeigetext auf der Rückseite (wenn Zelle == 1).
# Leer lassen, damit der Spaltenname selbst angezeigt wird.
DEFAULT_FLEX_LABELS: dict[str, str] = {}

# LÄNDERBAHN: Abkürzung -> Klartext (konfigurierbar).
DEFAULT_ABBR_LABELS: dict[str, str] = {
    "KF": "Kraftfahrer",
    "DL": "Dienstleiter",
    "SL": "Schichtleiter",
    "SCH": "Schaffner",
    "SE": "Servicekraft",
    "SIC": "Sicherheitsdienst",
    "T": "Technik",
    "V": "Verwaltung",
}

DEFAULT_OUTPUT: dict[str, Any] = {
    "target_dir": "",                # "" = Ausgabe-Ordner aus dem Hauptfenster
    "front_filename": "Front.pdf",
    "back_filename": "Back.pdf",
    "page_format": "A4",             # A4 | A5 | A6 | card | custom
    "page_custom_mm": [210.0, 297.0],
    "cards_per_row": 0,              # 0 = automatisch einpassen
    "cards_per_col": 0,              # 0 = automatisch einpassen
    "margin_mm": 10.0,
    "gap_mm": 5.0,
    "crop_marks": True,
    "crop_marks_len_mm": 3.0,
    "dpi": 300,
    "mirror_back": "none",           # none | long_edge (spiegeln) | short_edge (drehen)
    "single_files": False,
    "single_format": "pdf",          # pdf | png
    "combined_pdf": False,
    "combined_filename": "Kombiniert.pdf",
    "auto_status_csv": True,
    "status_filename": "Status.csv",
}

DEFAULTS: dict[str, Any] = {
    "version": SETTINGS_VERSION,
    "log_level": "INFO",
    "last_profile_id": "",
    "last_input_dir": "",
    "last_excel_path": "",
    "last_output_dir": "",
    "scan_recursive": True,
    "photo_formats": [".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff", ".heic", ".heif"],
    "matching_threshold": 0.62,      # Mindest-Score für Dateiname -> Person
    "sort_order": "name",            # name | dateiname | excel
    "window_geometry": "",           # zuletzt gewählte Fenstergröße/-position
    "crop_overrides": {},            # manuelle Zuschnittkorrekturen: Dateiname -> {offset_x, offset_y, zoom}
    "resolve_abbreviations": True,   # Abkürzungen als Klartext anzeigen
    "column_synonyms": DEFAULT_COLUMN_SYNONYMS,
    "flex_labels": DEFAULT_FLEX_LABELS,
    "abbr_labels": DEFAULT_ABBR_LABELS,
    # Zuordnungstabelle Berechtigungen: pro Berechtigung festlegen, aus
    # welcher Excel-Spalte sie gelesen wird und welche Werte 'gesetzt'/
    # 'nicht gesetzt' bedeuten (Reiter "Berechtigungen" in den Einstellungen)
    "berechtigungen": [],
    "output": DEFAULT_OUTPUT,
    # Farbschema der Oberfläche (hell/dunkel/individuell, alles einzeln änderbar)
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
        "on_primary": "#FFFFFF",
    },
}


def _deep_merge(base: dict, override: dict) -> dict:
    """Verschmelzt zwei dicts rekursiv (override gewinnt)."""
    result = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


class AppSettings:
    """Einstellungen mit automatischem Speichern (debounced, thread-sicher)."""

    def __init__(self, path: Path | None = None):
        self.path = path or paths.settings_file()
        self._lock = threading.Lock()
        self.data: dict[str, Any] = copy.deepcopy(DEFAULTS)
        self.load()

    # --- Persistenz -----------------------------------------------------
    def load(self) -> None:
        try:
            raw = json.loads(Path(self.path).read_text(encoding="utf-8"))
            self.data = _deep_merge(DEFAULTS, raw)
        except (OSError, json.JSONDecodeError, TypeError):
            self.data = copy.deepcopy(DEFAULTS)

    def save(self) -> None:
        with self._lock:
            try:
                Path(self.path).parent.mkdir(parents=True, exist_ok=True)
                tmp = Path(self.path).with_suffix(".tmp")
                tmp.write_text(
                    json.dumps(self.data, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                tmp.replace(self.path)
            except OSError:
                pass  # ohne Schreibrechte trotzdem lauffähig bleiben

    def reset_to_defaults(self) -> None:
        self.data = copy.deepcopy(DEFAULTS)
        self.save()

    # --- Zugriff --------------------------------------------------------
    def __getitem__(self, key: str) -> Any:
        return self.data[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.data[key] = value
        self.save()

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)

    @property
    def output(self) -> dict:
        return self.data.setdefault("output", copy.deepcopy(DEFAULT_OUTPUT))

    @property
    def column_synonyms(self) -> dict[str, list[str]]:
        return self.data.setdefault("column_synonyms", copy.deepcopy(DEFAULT_COLUMN_SYNONYMS))

    @property
    def flex_labels(self) -> dict[str, str]:
        return self.data.setdefault("flex_labels", {})

    @property
    def abbr_labels(self) -> dict[str, str]:
        return self.data.setdefault("abbr_labels", copy.deepcopy(DEFAULT_ABBR_LABELS))

    @property
    def berechtigungen(self) -> list:
        """Zuordnungstabelle: [{'name', 'spalte', 'gesetzt', 'nicht_gesetzt'}]."""
        return self.data.setdefault("berechtigungen", [])

    @property
    def ui(self) -> dict:
        return self.data.setdefault("ui", copy.deepcopy(DEFAULTS["ui"]))
