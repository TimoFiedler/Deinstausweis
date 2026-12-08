"""Tests für die verbesserte Robustheit (Meldungen, Randfälle, Warnungen)."""

from __future__ import annotations

from PIL import Image

from dienstausweis.excel_parser import parse_workbook
from dienstausweis.photo import process_photo

WIN = {"window_w_mm": 27.0, "window_h_mm": 36.0}


class TestFotoMeldungen:
    def test_defekte_datei_mit_empfehlung(self, tmp_path):
        p = tmp_path / "defekt.jpg"
        p.write_bytes(b"\xff\xd8 murks")
        res = process_photo(p, **WIN)
        assert res.status == "error"
        assert "erneut speichern" in res.message

    def test_zu_klein_mit_empfehlung(self, tmp_path):
        p = tmp_path / "mini.png"
        Image.new("RGB", (8, 8), (0, 0, 0)).save(p)
        res = process_photo(p, **WIN)
        assert res.status == "error"
        assert "zu klein" in res.message and "größeres" in res.message

    def test_ohne_gesicht_mit_empfehlung(self, faces_dir):
        res = process_photo(faces_dir / "noface.jpg", **WIN)
        assert res.status == "pruefen"
        assert "prüfen" in res.message

    def test_mehrere_gesichter(self, tmp_path, faces_dir):
        a = Image.open(faces_dir / "face_a.jpg")
        b = Image.open(faces_dir / "face_b.jpg")
        # Zwei Gesichter nebeneinander in einem Bild
        combo = Image.new("RGB", (a.width + b.width, max(a.height, b.height)), (255, 255, 255))
        combo.paste(a, (0, 0))
        combo.paste(b, (a.width, 0))
        p = tmp_path / "zwei.jpg"
        combo.save(p)
        res = process_photo(p, **WIN)
        assert res.status in ("ok", "pruefen")
        if "mehrere Gesichter" in res.message:
            assert "größte" in res.message

    def test_sicherheitsnetz(self, tmp_path, monkeypatch):
        """Unerwartete Fehler werden abgefangen und sauber gemeldet."""
        import dienstausweis.photo as photo_mod

        p = tmp_path / "x.jpg"
        Image.new("RGB", (50, 50), (1, 2, 3)).save(p)
        monkeypatch.setattr(photo_mod, "_detect_faces",
                            lambda g: (_ for _ in ()).throw(RuntimeError("boom")))
        res = process_photo(p, **WIN)
        assert res.status == "error"
        assert "erneut speichern" in res.message


class TestExcelWarnungen:
    def test_ausgeblendetes_blatt(self, tmp_path, write_xlsx):
        path = write_xlsx(tmp_path / "m.xlsx", {
            "Sichtbar": [["Nachname", "Vorname"], ["Müller", "Anna"]],
            "Versteckt": [["Nachname", "Vorname"], ["Schmidt", "Tobias"]],
        })
        from openpyxl import load_workbook

        wb = load_workbook(str(path))
        wb["Versteckt"].sheet_state = "hidden"
        wb.save(str(path))
        sheets = {s.name: s for s in parse_workbook(path).sheets}
        assert any("ausgeblendet" in w for w in sheets["Versteckt"].warnings)

    def test_flex_unbekannte_werte_mit_zeile(self, tmp_path, write_xlsx):
        path = write_xlsx(tmp_path / "m.xlsx", {"Tabelle1": [
            ["Nachname", "Vorname", "Service", "Notiz"],
            ["Müller", "Anna", 1, "vielleicht"],
        ]})
        sheet = parse_workbook(path).sheets[0]
        warnung = next(w for w in sheet.warnings if "außerhalb 0/1" in w)
        assert "Zeile 2" in warnung and "Notiz" in warnung
        # Unbekannte Werte werden ignoriert
        assert sheet.persons[0].flex_items == ["Service"]

    def test_warnung_nur_einmal_pro_spalte(self, tmp_path, write_xlsx):
        path = write_xlsx(tmp_path / "m.xlsx", {"Tabelle1": [
            ["Nachname", "Vorname", "Service"],
            ["A", "B", 1],
            ["C", "D", 0],
            ["E", "F", "vielleicht"],
            ["G", "H", "eventuell"],
        ]})
        sheet = parse_workbook(path).sheets[0]
        assert sheet.format == "flex"
        assert sum(1 for w in sheet.warnings if "außerhalb 0/1" in w) == 1
