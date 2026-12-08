"""Tests für Profil-Speicherung, Import/Export, Duplizieren."""

from __future__ import annotations

import json

from dienstausweis import profiles_io
from dienstausweis.models import CardLayout, Profile


class TestPersistenz:
    def test_save_load_roundtrip(self, data_dir):
        prof = profiles_io.create_default_profile("Test")
        profiles_io.save_profile(prof)
        geladen = profiles_io.load_profile(profiles_io.profile_path(prof.id))
        assert geladen.name == "Test"
        assert geladen.to_dict() == prof.to_dict()

    def test_list_profiles(self, data_dir):
        for name in ("Alpha", "Beta"):
            profiles_io.save_profile(profiles_io.create_default_profile(name))
        names = [p.name for p in profiles_io.list_profiles()]
        assert names == ["Alpha", "Beta"]

    def test_defekte_json_wird_uebersprungen(self, data_dir):
        (data_dir / "profiles").mkdir(parents=True, exist_ok=True)
        (data_dir / "profiles" / "defekt.json").write_text("{kaputt", encoding="utf-8")
        good = profiles_io.create_default_profile("Gut")
        profiles_io.save_profile(good)
        assert [p.name for p in profiles_io.list_profiles()] == ["Gut"]

    def test_delete(self, data_dir):
        prof = profiles_io.create_default_profile("Weg")
        profiles_io.save_profile(prof)
        profiles_io.delete_profile(prof)
        assert profiles_io.list_profiles() == []

    def test_ensure_default(self, data_dir):
        profiles = profiles_io.ensure_default_profiles()
        assert len(profiles) == 1
        # zweiter Aufruf erzeugt nichts Neues
        assert len(profiles_io.ensure_default_profiles()) == 1


class TestDuplizierenImportExport:
    def test_duplicate_neue_ids(self, data_dir):
        prof = profiles_io.create_default_profile("Original")
        profiles_io.save_profile(prof)
        copy = profiles_io.duplicate_profile(prof)
        assert copy.id != prof.id
        assert copy.name == "Original (Kopie)"
        assert copy.layouts[0].id != prof.layouts[0].id
        assert copy.active_layout_id == copy.layouts[0].id

    def test_export_import(self, data_dir, tmp_path):
        prof = profiles_io.create_default_profile("Quelle")
        out = tmp_path / "p.json"
        profiles_io.export_profile(prof, out)
        imported = profiles_io.import_profile(out)
        assert imported.name == "Quelle"
        assert imported.id != prof.id
        assert imported.layouts[0].id != prof.layouts[0].id

    def test_import_layout(self, tmp_path):
        lay = profiles_io.create_default_layout()
        out = tmp_path / "l.json"
        profiles_io.export_layout(lay, out)
        imported = profiles_io.import_layout(out)
        assert imported.id != lay.id
        assert imported.name == lay.name

    def test_json_ist_utf8_mit_umlauten(self, data_dir):
        prof = Profile(name="Prüf-Übergröße", layouts=[CardLayout()])
        path = profiles_io.save_profile(prof)
        raw = json.loads(path.read_text(encoding="utf-8"))
        assert raw["name"] == "Prüf-Übergröße"
