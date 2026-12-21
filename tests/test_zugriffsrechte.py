"""Zugriffsrechte, Dateisperren und fehlende Berechtigungs-Spalten."""

from __future__ import annotations

from pathlib import Path

from dienstausweis import paths
from dienstausweis.excel_parser import parse_workbook
from dienstausweis.models import LayoutElement
from dienstausweis.pipeline import _verwaiste_berechtigungen, run_generation
from dienstausweis.profiles_io import create_default_profile
from dienstausweis.settings import AppSettings


def test_beschreibbarer_ordner(tmp_path):
    (tmp_path / "Front.pdf").write_bytes(b"alt")
    assert paths.check_writable(tmp_path, ["Front.pdf", "Back.pdf"]) == ""
    assert (tmp_path / "Front.pdf").read_bytes() == b"alt"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["Front.pdf"]


def test_gesperrte_datei_bricht_vor_der_verarbeitung_ab(tmp_path, data_dir, monkeypatch):
    ziel = tmp_path / "out"
    ziel.mkdir()
    (ziel / "Front.pdf").write_bytes(b"alt")
    original = Path.open

    def gesperrt(self, *args, **kwargs):
        if self.name == "Front.pdf":
            raise PermissionError(13, "gesperrt", str(self))
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", gesperrt)
    result = run_generation(AppSettings(tmp_path / "s.json"), create_default_profile("T"), None,
                            tmp_path, tmp_path / "fehlt.xlsx", ziel)
    assert len(result.errors) == 1
    assert "Kein Zugriff" in result.errors[0] and "Front.pdf" in result.errors[0]


def test_fehlende_spalte_wird_gemeldet(tmp_path, write_xlsx):
    s = AppSettings(tmp_path / "s.json")
    s.berechtigungen.append({"name": "Presse", "spalte": "Umbenannt"})
    pfad = write_xlsx(tmp_path / "p.xlsx", {"FLEX": [["Nachname", "Vorname"], ["A", "B"]]})
    warnungen = parse_workbook(pfad, s).sheets[0].warnings
    assert any("Presse" in w and "Umbenannt" in w for w in warnungen)


def test_verwaiste_berechtigung_im_layout(tmp_path):
    s = AppSettings(tmp_path / "s.json")
    s.berechtigungen.append({"name": "Neu", "spalte": "X"})
    layout = create_default_profile("T").active_layout()
    for name in ("Neu", "Alt", "Spalte"):
        layout.back_elements.append(LayoutElement(type="kreuz", field=f"berechtigungen.{name}"))
    assert _verwaiste_berechtigungen(layout, s, ["Spalte"]) == ["Alt"]
