"""Regressionen: Einstellungen dürfen weder einfrieren noch abstürzen."""

from __future__ import annotations

import json
import time

import pytest
from openpyxl import Workbook
from openpyxl.styles import Font

from dienstausweis.excel_parser import lese_vorschau, parse_workbook, workbook_headers
from dienstausweis.settings import AppSettings


@pytest.fixture
def aufgeblaehte_datei(tmp_path):
    """Eine formatierte, leere Zelle am Blattende (XFD1048576)."""
    wb = Workbook()
    ws = wb.active
    ws.append(["Nachname", "Vorname", "Bereich", "Presse"])
    ws.append(["Muster", "Erika", "Betrieb", 1])
    ws.cell(row=1048576, column=16384).font = Font(bold=True)
    pfad = tmp_path / "gross.xlsx"
    wb.save(pfad)
    return pfad


def test_formatierte_leerzellen_blockieren_nicht(aufgeblaehte_datei):
    start = time.perf_counter()
    blaetter = lese_vorschau(aufgeblaehte_datei)
    kopf = workbook_headers(aufgeblaehte_datei)
    personen = parse_workbook(aufgeblaehte_datei).sheets[0].persons
    assert time.perf_counter() - start < 30      # vorher: viele Minuten
    assert blaetter[0][1] == kopf == ["Nachname", "Vorname", "Bereich", "Presse"]
    assert len(personen) == 1


@pytest.mark.parametrize("kaputt", [
    {"berechtigungen": None},
    {"output": {"page_custom_mm": []}},
    {"column_synonyms": None},
    {"ui": {"font_size": "abc", "accent": "keine-farbe"}},
    [1, 2, 3],
])
def test_beschaedigte_einstellungen_fallen_auf_standard_zurueck(tmp_path, kaputt):
    pfad = tmp_path / "settings.json"
    pfad.write_text(json.dumps(kaputt), encoding="utf-8")
    s = AppSettings(pfad)
    assert s.berechtigungen == []
    assert len(s.output["page_custom_mm"]) == 2
    assert s.column_synonyms["nachname"]
    assert s.ui["font_size"] == 10
    assert s.ui["accent"].startswith("#")


def test_gueltige_werte_bleiben_erhalten(tmp_path):
    pfad = tmp_path / "settings.json"
    pfad.write_text(json.dumps({"ui": {"font_size": "12", "title": "#112233"}, "neu": 1}),
                    encoding="utf-8")
    s = AppSettings(pfad)
    assert (s.ui["font_size"], s.ui["title"], s.get("neu")) == (12, "#112233", 1)
