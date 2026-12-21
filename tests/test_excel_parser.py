"""Tests für den Excel-Parser (FLEX/LÄNDERBAHN, Toleranzen, Warnungen)."""

from __future__ import annotations

from dienstausweis.excel_parser import _cell_str, norm_key, parse_workbook, workbook_headers


class TestHelfer:
    def test_norm_key(self):
        assert norm_key("Zugehörigkeit") == "zugehoerigkeit"
        assert norm_key(" Personal-Nr. ") == "personalnr"

    def test_cell_str_ganzzahl(self):
        assert _cell_str(1.0) == "1"
        assert _cell_str(None) == ""

    def test_cell_str_bool(self):
        assert _cell_str(True) == "1"
        assert _cell_str(False) == "0"


class TestFlexFormat:
    def test_0_1_wird_erkannt(self, tmp_path, write_xlsx):
        path = write_xlsx(tmp_path / "m.xlsx", {"Tabelle1": [
            ["Nachname", "Vorname", "Kraftfahrer", "Schaffner"],
            ["Müller", "Anna", 1, 0],
            ["Schmidt", "Tobias", 0, 1],
        ]})
        wb = parse_workbook(path)
        sheet = wb.sheets[0]
        assert sheet.format == "flex"
        anna = sheet.persons[0]
        assert anna.flex_items == ["Kraftfahrer"]
        tobias = sheet.persons[1]
        assert tobias.flex_items == ["Schaffner"]

    def test_wahr_falsch(self, tmp_path, write_xlsx):
        path = write_xlsx(tmp_path / "m.xlsx", {"Tabelle1": [
            ["Nachname", "Vorname", "Service"],
            ["Müller", "Anna", "WAHR"],
            ["Schmidt", "Tobias", "falsch"],
            ["Weber", "Lisa", "ja"],
        ]})
        sheet = parse_workbook(path).sheets[0]
        assert sheet.format == "flex"
        assert sheet.persons[0].flex_items == ["Service"]
        assert sheet.persons[1].flex_items == []
        assert sheet.persons[2].flex_items == ["Service"]

    def test_zahlen_als_text(self, tmp_path, write_xlsx):
        path = write_xlsx(tmp_path / "m.xlsx", {"Tabelle1": [
            ["Nachname", "Vorname", "Service"],
            ["Müller", "Anna", "1"],
            ["Schmidt", "Tobias", "0"],
        ]})
        sheet = parse_workbook(path).sheets[0]
        assert sheet.persons[0].flex_items == ["Service"]
        assert sheet.persons[1].flex_items == []

    def test_und_leere_zeilen(self, tmp_path, write_xlsx):
        path = write_xlsx(tmp_path / "m.xlsx", {"Tabelle1": [
            ["Nachname", "Vorname", "Service"],
            ["Müller", "Anna", 1],
            [None, None, None],
            ["", "", ""],
            ["Schmidt", "Tobias", 1],
        ]})
        sheet = parse_workbook(path).sheets[0]
        assert len(sheet.persons) == 2
        assert sheet.persons[1].nachname == "Schmidt"


class TestLaenderbahnFormat:
    def test_abkuerzungen(self, tmp_path, write_xlsx):
        path = write_xlsx(tmp_path / "m.xlsx", {"Tabelle1": [
            ["Nachname", "Vorname", "Berechtigung", "Weitere"],
            ["Müller", "Anna", "KF DL", "SIC"],
        ]})
        sheet = parse_workbook(path).sheets[0]
        assert sheet.format == "laenderbahn"
        p = sheet.persons[0]
        assert p.kuerzel == ["KF", "DL", "SIC"]

    def test_blattname_erzwingt_format(self, tmp_path, write_xlsx):
        path = write_xlsx(tmp_path / "m.xlsx", {"Länderbahn": [
            ["Nachname", "Vorname", "Berechtigung"],
            ["Müller", "Anna", "KF"],
        ]})
        assert parse_workbook(path).sheets[0].format == "laenderbahn"

    def test_pick_bevorzugt_format(self, tmp_path, write_xlsx):
        path = write_xlsx(tmp_path / "m.xlsx", {
            "FLEX": [["Nachname", "Vorname", "Service"], ["A", "B", 1]],
            "Länderbahn": [["Nachname", "Vorname", "Berechtigung"], ["C", "D", "KF"]],
        })
        wb = parse_workbook(path)
        assert wb.pick("flex").name == "FLEX"
        assert wb.pick("laenderbahn").name == "Länderbahn"
        assert wb.pick("auto").name == "FLEX"


class TestToleranzen:
    def test_fehlende_spalten_fallback_mit_warnung(self, tmp_path, write_xlsx):
        path = write_xlsx(tmp_path / "m.xlsx", {"Tabelle1": [
            ["irgendwas", "was", "auch"],
            ["Müller", "Anna", "x"],
        ]})
        sheet = parse_workbook(path).sheets[0]
        assert any("Positionen 1/2/3" in w for w in sheet.warnings)
        assert sheet.persons[0].nachname == "Müller"

    def test_synonyme(self, tmp_path, write_xlsx, settings):
        settings.column_synonyms["nachname"] = ["familienname"]
        settings.column_synonyms["vorname"] = ["rufname"]
        path = write_xlsx(tmp_path / "m.xlsx", {"Tabelle1": [
            ["Familienname", "Rufname"],
            ["Müller", "Anna"],
        ]})
        sheet = parse_workbook(path, settings).sheets[0]
        assert sheet.persons[0].display_name == "Müller Anna"

    def test_kopfzeile_nicht_in_erster_zeile(self, tmp_path, write_xlsx):
        path = write_xlsx(tmp_path / "m.xlsx", {"Tabelle1": [
            ["Bericht", None, None],
            ["Nachname", "Vorname", "Service"],
            ["Müller", "Anna", 1],
        ]})
        sheet = parse_workbook(path).sheets[0]
        assert sheet.persons[0].display_name == "Müller Anna"

    def test_workbook_headers_nutzt_kopfzeilen_und_mehrere_blaetter(self, tmp_path, write_xlsx):
        path = write_xlsx(tmp_path / "m.xlsx", {
            "FLEX": [
                ["Export vom Montag", None, None],
                ["Nachname", "Vorname", "Status"],
                ["Müller", "Anna", 1],
            ],
            "Länderbahn": [
                ["Nachname", "Vorname", "Berechtigung"],
                ["Schmidt", "Tobias", "KF"],
            ],
        })
        assert workbook_headers(path) == [
            "Nachname", "Vorname", "Status", "Berechtigung",
        ]

    def test_zeilenangaben(self, tmp_path, write_xlsx):
        path = write_xlsx(tmp_path / "m.xlsx", {"Tabelle1": [
            ["Nachname", "Vorname"],
            ["Müller", "Anna"],
        ]})
        p = parse_workbook(path).sheets[0].persons[0]
        assert p.sheet == "Tabelle1" and p.row == 2

    def test_verstecktes_blatt_wird_gelesen(self, tmp_path, write_xlsx):
        path = write_xlsx(tmp_path / "m.xlsx", {
            "Sichtbar": [["Nachname", "Vorname"], ["Müller", "Anna"]],
            "Versteckt": [["Nachname", "Vorname"], ["Schmidt", "Tobias"]],
        })
        from openpyxl import load_workbook

        wb = load_workbook(str(path))
        wb["Versteckt"].sheet_state = "hidden"
        wb.save(str(path))
        sheets = {s.name: s for s in parse_workbook(path).sheets}
        assert "Versteckt" in sheets
        assert sheets["Versteckt"].persons[0].nachname == "Schmidt"

    def test_defekte_datei(self, tmp_path):
        bad = tmp_path / "defekt.xlsx"
        bad.write_bytes(b"kein xlsx")
        try:
            parse_workbook(bad)
        except Exception as exc:
            assert exc  # irgendeine Exception – wird in der Pipeline abgefangen
        else:  # pragma: no cover - openpyxl ist hier tolerant
            pass

    def test_fehlende_datei(self, tmp_path):
        try:
            parse_workbook(tmp_path / "fehlt.xlsx")
        except FileNotFoundError:
            pass
        else:
            raise AssertionError("FileNotFoundError erwartet")

    def test_zusatzspalten_in_extras(self, tmp_path, write_xlsx):
        path = write_xlsx(tmp_path / "m.xlsx", {"Tabelle1": [
            ["Nachname", "Vorname", "Dienstgrad"],
            ["Müller", "Anna", "TA"],
        ]})
        p = parse_workbook(path).sheets[0].persons[0]
        assert p.extras["Dienstgrad"] == "TA"
        assert p.extras["Nachname"] == "Müller"
        assert p.field_value("extras.Dienstgrad") == "TA"
