"""Tests für das Datenformat-Schema (Versionsfeld + Migration)."""

from __future__ import annotations

import json

from dienstausweis.models import SCHEMA_VERSION, CardLayout, Profile, migrate_dict
from dienstausweis.profiles_io import create_default_profile, export_layout, save_profile


class TestSchemaVersion:
    def test_neue_dateien_tragen_die_version(self):
        prof = create_default_profile("Versioniert")
        daten = prof.to_dict()
        assert daten["schema_version"] == SCHEMA_VERSION
        assert daten["layouts"][0]["schema_version"] == SCHEMA_VERSION

    def test_alte_datei_ohne_feld_laedt(self):
        """Profile aus Version 1.0–1.3 ohne schema_version müssen laden."""
        alt = {
            "id": "profile-alt", "name": "Alt", "active_layout_id": "layout-alt",
            "layouts": [{
                "id": "layout-alt", "name": "Standard",
                "card": {"width_mm": 85.6, "height_mm": 53.98,
                         "background": "#ffffff", "corner_radius_mm": 3.18},
                "front": {"elements": [{"type": "text", "x_mm": 5, "y_mm": 5,
                                        "w_mm": 30, "h_mm": 10, "text": "Hallo"}]},
                "back": {"elements": []},
                "back_format": "flex",
            }],
        }
        prof = Profile.from_dict(alt)
        assert prof.name == "Alt"
        lay = prof.active_layout()
        assert lay.back_format == "flex"
        assert lay.front_elements[0].text == "Hallo"

    def test_neuere_version_wird_tolerant_gelesen(self):
        neu = {"schema_version": 99, "id": "p", "name": "Zukunft",
               "layouts": [], "unbekanntes_feld": "egal"}
        daten, hinweise = migrate_dict(neu, "Profil")
        assert daten is neu
        assert any("99" in h for h in hinweise)
        prof = Profile.from_dict(neu)   # darf nicht werfen
        assert prof.name == "Zukunft"

    def test_rundlauf_behaelt_version(self, data_dir, tmp_path):
        prof = create_default_profile("Rundlauf")
        save_profile(prof)
        pfad = tmp_path / "layout.json"
        export_layout(prof.active_layout(), pfad)
        daten = json.loads(pfad.read_text(encoding="utf-8"))
        assert daten["schema_version"] == SCHEMA_VERSION
        lay = CardLayout.from_dict(daten)
        assert lay.name == prof.active_layout().name

    def test_migrate_setzt_feld_nach(self):
        daten, hinweise = migrate_dict({"id": "x"}, "Test")
        assert daten["schema_version"] == SCHEMA_VERSION
        assert not hinweise
