"""Erzeugt die Beispiel-Dateien im Ordner examples/ (Profil + Mitarbeiter.xlsx).

Aufruf:  PYTHONPATH=src python3 build/export_examples.py
"""

import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))

from openpyxl import Workbook  # noqa: E402

from dienstausweis.profiles_io import create_default_profile, export_profile  # noqa: E402


def main() -> None:
    out = PROJECT / "examples"
    out.mkdir(exist_ok=True)

    # --- Beispielprofil (Standard-Layout CR80) -------------------------
    profile = create_default_profile("Beispielprofil")
    export_profile(profile, out / "Beispielprofil.json")

    # --- Mitarbeiter.xlsx mit beiden Blättern --------------------------
    wb = Workbook()
    ws = wb.active
    ws.title = "FLEX"
    ws.append(["Nachname", "Vorname", "Zugehörigkeit", "Personalnummer",
               "Kraftfahrer", "Schaffner", "Service", "Sicherheit"])
    rows = [
        ["Müller", "Anna", "Verkehr", "P1001", 1, 0, 1, 0],
        ["Schmidt", "Tobias", "Betrieb", "P1002", 0, 1, 1, 0],
        ["Weber", "Lisa", "Service", "P1003", 0, 0, 1, 1],
        ["Khan", "Murat", "Verkehr", "P1004", 1, 1, 0, 0],
    ]
    for row in rows:
        ws.append(row)

    ws2 = wb.create_sheet("Länderbahn")
    ws2.append(["Nachname", "Vorname", "Zugehörigkeit", "Personalnummer",
                "Berechtigung", "Weitere"])
    rows2 = [
        ["Müller", "Anna", "Verkehr", "P1001", "KF", "DL"],
        ["Schmidt", "Tobias", "Betrieb", "P1002", "SCH SE", "SIC"],
        ["Weber", "Lisa", "Service", "P1003", "SE", "T"],
        ["Khan", "Murat", "Verkehr", "P1004", "KF SL", "V"],
    ]
    for row in rows2:
        ws2.append(row)
    wb.save(out / "Mitarbeiter.xlsx")

    print(f"Beispiele geschrieben nach: {out}")


if __name__ == "__main__":
    main()
