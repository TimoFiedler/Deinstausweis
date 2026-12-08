"""Tests für AppSettings (Defaults, Merge, Persistenz, Rücksetzen)."""

from __future__ import annotations

import json

from dienstausweis.settings import DEFAULTS, AppSettings


class TestLaden:
    def test_defaults(self, data_dir):
        s = AppSettings(data_dir / "s.json")
        assert s.get("sort_order") == "name"
        assert s.output["dpi"] == 300
        assert s.ui["preset"] == "hell"

    def test_unvollstaendige_datei_wird_ergaenzt(self, data_dir):
        path = data_dir / "s.json"
        path.write_text(json.dumps({"sort_order": "excel", "ui": {"font_size": 12}}),
                        encoding="utf-8")
        s = AppSettings(path)
        assert s.get("sort_order") == "excel"
        assert s.ui["font_size"] == 12
        assert s.ui["background"] == DEFAULTS["ui"]["background"]  # Default ergänzt

    def test_defekte_datei_faellt_auf_defaults(self, data_dir):
        path = data_dir / "s.json"
        path.write_text("{kaputt", encoding="utf-8")
        s = AppSettings(path)
        assert s.get("sort_order") == "name"

    def test_unbekannte_schluessel_bleiben(self, data_dir):
        path = data_dir / "s.json"
        path.write_text(json.dumps({"zukunfts_key": 42}), encoding="utf-8")
        s = AppSettings(path)
        assert s.get("zukunfts_key") == 42


class TestSpeichern:
    def test_save_load(self, data_dir):
        path = data_dir / "s.json"
        s = AppSettings(path)
        s["sort_order"] = "dateiname"
        s2 = AppSettings(path)
        assert s2.get("sort_order") == "dateiname"

    def test_reset(self, data_dir):
        path = data_dir / "s.json"
        s = AppSettings(path)
        s["sort_order"] = "excel"
        s.reset_to_defaults()
        assert AppSettings(path).get("sort_order") == "name"

    def test_ohne_schreibrechte_bleibt_brauchbar(self, data_dir, monkeypatch):
        s = AppSettings(data_dir / "s.json")
        monkeypatch.setattr("pathlib.Path.write_text",
                            lambda *a, **k: (_ for _ in ()).throw(OSError("nope")))
        s["sort_order"] = "excel"  # darf nicht werfen
        assert s.get("sort_order") == "excel"


class TestZugriff:
    def test_properties_setdefault(self, data_dir):
        s = AppSettings(data_dir / "s.json")
        s.data.pop("output", None)
        assert s.output["margin_mm"] == 10.0
        assert "output" in s.data

    def test_column_synonyms(self, settings):
        assert "nachname" in settings.column_synonyms
        settings.column_synonyms["nachname"] = ["familienname"]
        assert settings.column_synonyms["nachname"] == ["familienname"]
