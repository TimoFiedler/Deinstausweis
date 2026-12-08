"""Tests für Statuszeilen und CSV-Export."""

from __future__ import annotations

from pathlib import Path

from dienstausweis.models import GenerationResult, Person, PersonRecord, PhotoResult
from dienstausweis.status import CSV_HEADER, build_status_rows, export_csv


def _result() -> GenerationResult:
    res = GenerationResult()
    res.records = [
        PersonRecord(person=Person(nachname="Müller", vorname="Anna", personalnummer="P1",
                                   zugehoerigkeit="B1"),
                     photo_path="input/ma.jpg",
                     photo=PhotoResult(status="ok", message="Augen erkannt.")),
        PersonRecord(person=Person(nachname="Schmidt", vorname="Tobias"),
                     photo_path="input/st.jpg",
                     photo=PhotoResult(status="pruefen", message="Augen nicht erkannt.")),
        PersonRecord(person=Person(nachname="Weber", vorname="Lisa"),
                     photo_path="input/wl.jpg",
                     photo=PhotoResult(status="error", message="Bild defekt.")),
        PersonRecord(person=Person(nachname="Meyer", vorname="Julia"),
                     photo=None),
    ]
    res.orphans = ["input/fremd.jpg"]
    return res


class TestStatusRows:
    def test_alle_zustaende(self):
        rows = build_status_rows(_result())
        assert len(rows) == 5
        assert rows[0][4] == "ja" and rows[0][5] == "Augen erkannt"
        assert rows[1][5] == "prüfen"
        assert rows[2][5] == "Fehler"
        assert rows[3][4] == "nein" and rows[3][6] == "Kein Foto im Input-Ordner."
        assert rows[4][1] == "" and rows[4][6].startswith("Foto ohne Eintrag")

    def test_csv_header(self):
        assert len(CSV_HEADER) == 7


class TestCsvExport:
    def test_export(self, tmp_path):
        rows = build_status_rows(_result())
        path = export_csv(rows, tmp_path / "Status.csv")
        raw = Path(path).read_bytes()
        assert raw.startswith(b"\xef\xbb\xbf")  # UTF-8-BOM für Excel
        text = raw.decode("utf-8-sig")
        lines = text.splitlines()
        assert lines[0].startswith("Dateiname Foto;Name;")
        assert len(lines) == 6  # Header + 5 Zeilen
        assert "Müller Anna" in text

    def test_ordner_wird_angelegt(self, tmp_path):
        export_csv([["a"]], tmp_path / "neu" / "s.csv")
        assert (tmp_path / "neu" / "s.csv").is_file()
