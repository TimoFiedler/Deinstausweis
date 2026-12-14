"""Tests für die Berechtigungs-Zuordnung (Excel → Kreuze) und das Lesen der Werte."""

from __future__ import annotations

import json
from pathlib import Path

from dienstausweis.excel_parser import parse_workbook, wende_berechtigungen_an
from dienstausweis.models import CardLayout, Person
from dienstausweis.rendering import render_side

REPO = Path(__file__).resolve().parents[1]


class TestWerteLesen:
    def test_standard_werte(self, settings, write_xlsx, tmp_path):
        pfad = write_xlsx(tmp_path / "p.xlsx", {"FLEX": [
            ["Name", "Vorname", "EBO64a", "Presse"],
            ["A", "B", 1, 0],
            ["C", "D", "x", "wahr"],
            ["E", "F", 0, "falsch"],
        ]})
        sheet = parse_workbook(pfad, settings).sheets[0]
        # ohne Zuordnung: Standard-FLEX-Erkennung (1/wahr/x …) füllt flex_items
        assert sheet.persons[0].flex_items == ["EBO64a"]
        assert sheet.persons[1].flex_items == ["EBO64a", "Presse"]
        assert sheet.persons[2].flex_items == []
        assert "EBO64a" in sheet.persons[0].extras
        assert sheet.persons[0].extras["EBO64a"] == "1"

    def test_kreuze_folgen_0_1_ohne_zuordnung(self, settings, write_xlsx, tmp_path):
        pfad = write_xlsx(tmp_path / "p.xlsx", {"FLEX": [
            ["Name", "Vorname", "EBO64a"],
            ["A", "B", 1],
            ["C", "D", 0],
        ]})
        daten = json.loads(
            (REPO / "examples" / "layout_vlexx.json").read_text(encoding="utf-8"))
        lay = CardLayout.from_dict(daten)
        for e in lay.back_elements:
            if e.type == "kreuz":
                e.field = "extras.EBO64a"
                e.extra.pop("schluessel", None)
        sheet = parse_workbook(pfad, settings).sheets[0]
        img_a = render_side(lay, "back", sheet.persons[0], None, dpi=150)
        img_b = render_side(lay, "back", sheet.persons[1], None, dpi=150)
        assert img_a.tobytes() != img_b.tobytes()


class TestZuordnungstabelle:
    def test_spalte_wird_zugeordnet(self, settings, write_xlsx, tmp_path):
        settings.berechtigungen.append({
            "name": "Eisenbahnbediensteter gem. § 64a EBO",
            "spalte": "EBO64a",
            "gesetzt": "1, x, ja",
            "nicht_gesetzt": "nein",
        })
        pfad = write_xlsx(tmp_path / "p.xlsx", {"FLEX": [
            ["Name", "Vorname", "EBO64a", "Presse"],
            ["A", "B", "x", ""],
            ["C", "D", "nein", "1"],
            ["E", "F", 0, 0],
        ]})
        sheet = parse_workbook(pfad, settings).sheets[0]
        a, b, c = sheet.persons
        assert "Eisenbahnbediensteter gem. § 64a EBO" in a.flex_items
        assert "Eisenbahnbediensteter gem. § 64a EBO" not in b.flex_items
        assert "Eisenbahnbediensteter gem. § 64a EBO" not in c.flex_items
        # Zusätzlich als extra.<Name> verfügbar (1/0)
        assert a.extras["Eisenbahnbediensteter gem. § 64a EBO"] == "1"
        assert b.extras["Eisenbahnbediensteter gem. § 64a EBO"] == "0"

    def test_nicht_gesetzt_hat_vorrang(self, settings):
        p = Person(nachname="A", vorname="B")
        p.extras["X"] = "1"
        wende_berechtigungen_an(p, [{
            "name": "Test", "spalte": "X",
            "gesetzt": "1", "nicht_gesetzt": "1",
        }])
        assert "Test" not in p.flex_items

    def test_spalte_gross_klein_egal(self, settings):
        p = Person(nachname="A", vorname="B")
        p.extras["EVU Notdienst"] = "JA"
        wende_berechtigungen_an(p, [{
            "name": "Notdienst", "spalte": "evu notdienst", "gesetzt": "", "nicht_gesetzt": "",
        }])
        assert "Notdienst" in p.flex_items   # 'ja' als Standard-Wahrheitswert

    def test_leere_spalte_nicht_gesetzt(self, settings):
        p = Person(nachname="A", vorname="B")
        wende_berechtigungen_an(p, [{
            "name": "Fehlt", "spalte": "GibtsNicht", "gesetzt": "", "nicht_gesetzt": "",
        }])
        assert "Fehlt" not in p.flex_items
        assert p.extras["Fehlt"] == "0"

    def test_kreuz_folgt_zuordnung(self, settings, write_xlsx, tmp_path):
        """End-to-End: Zuordnung → flex_items → Kreuz auf der Rückseite."""
        settings.berechtigungen.append({
            "name": "Eisenbahnbediensteter gem. § 64a EBO",
            "spalte": "EBO Spalte",
            "gesetzt": "1",
            "nicht_gesetzt": "",
        })
        pfad = write_xlsx(tmp_path / "p.xlsx", {"FLEX": [
            ["Name", "Vorname", "EBO Spalte"],
            ["A", "B", 1],
            ["C", "D", 0],
        ]})
        daten = json.loads(
            (REPO / "examples" / "layout_vlexx.json").read_text(encoding="utf-8"))
        lay = CardLayout.from_dict(daten)
        sheet = parse_workbook(pfad, settings).sheets[0]
        kreuz = [e for e in lay.back_elements
                 if e.type == "kreuz"
                 and e.extra.get("schluessel") == "Eisenbahnbediensteter gem. § 64a EBO"][0]
        from dienstausweis.rendering import _kreuz_gesetzt
        assert _kreuz_gesetzt(kreuz, sheet.persons[0]) is True
        assert _kreuz_gesetzt(kreuz, sheet.persons[1]) is False

    def test_einstellungen_rundlauf(self, settings, tmp_path):
        settings.berechtigungen.append({"name": "A", "spalte": "B",
                                        "gesetzt": "1", "nicht_gesetzt": "0"})
        settings.save()
        from dienstausweis.settings import AppSettings
        wieder = AppSettings(settings.path)
        assert wieder.berechtigungen[0]["name"] == "A"
        assert wieder.berechtigungen[0]["spalte"] == "B"
