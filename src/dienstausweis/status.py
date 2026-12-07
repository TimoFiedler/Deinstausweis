"""Statusübersicht: wer hat ein Foto, wer keins, wo ist Nachprüfung nötig,
und welche Fotos ohne Excel-Eintrag dastehen. Export als CSV."""

from __future__ import annotations

import csv
from pathlib import Path

from .models import GenerationResult

CSV_HEADER = [
    "Dateiname Foto",
    "Name",
    "Personalnummer",
    "Zugehoerigkeit",
    "Foto",
    "Erkennung",
    "Bemerkung",
]


def build_status_rows(result: GenerationResult) -> list[list[str]]:
    """Tabellenzeilen für die Statusanzeige (auch für den CSV-Export)."""
    rows: list[list[str]] = []
    for rec in result.records:
        status = rec.photo_status
        if status == "ok":
            foto, erk = "ja", "Augen erkannt"
        elif status == "pruefen":
            foto, erk = "ja", "prüfen"
        elif status == "error":
            foto, erk = "ja", "Fehler"
        else:
            foto, erk = "nein", "-"
        bemerkung = rec.photo.message if rec.photo else "Kein Foto im Input-Ordner."
        rows.append([
            Path(rec.photo_path).name if rec.photo_path else "",
            rec.person.display_name,
            rec.person.personalnummer,
            rec.person.zugehoerigkeit,
            foto,
            erk,
            bemerkung,
        ])
    for orphan in result.orphans:
        rows.append([
            Path(orphan).name,
            "",
            "",
            "",
            "ja",
            "-",
            "Foto ohne Eintrag in der Mitarbeiter.xlsx.",
        ])
    return rows


def export_csv(rows: list[list[str]], path: str | Path) -> str:
    """CSV mit Semikolon und UTF-8-BOM (öffnet sauber in Excel)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh, delimiter=";")
        writer.writerow(CSV_HEADER)
        writer.writerows(rows)
    return str(path)
