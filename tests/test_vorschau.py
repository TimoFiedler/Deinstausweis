"""Tests für die manuelle Zuschnittkorrektur (Offset/Zoom, gespeichert)."""

from __future__ import annotations

from dienstausweis.photo import process_photo
from dienstausweis.pipeline import run_generation
from dienstausweis.profiles_io import create_default_profile
from dienstausweis.selftest import create_test_data

WIN = {"window_w_mm": 27.0, "window_h_mm": 36.0}


class TestOffsetZoom:
    def test_offset_verschiebt_den_ausschnitt(self, faces_dir):
        basis = process_photo(faces_dir / "face_a.jpg", **WIN, dpi=72)
        verschoben = process_photo(faces_dir / "face_a.jpg", **WIN, dpi=72,
                                   crop_offset=(0.3, 0.0))
        assert verschoben.image.size == basis.image.size
        assert verschoben.image.tobytes() != basis.image.tobytes()

    def test_zoom_veraendert_den_ausschnitt(self, faces_dir):
        basis = process_photo(faces_dir / "face_a.jpg", **WIN, dpi=72)
        nah = process_photo(faces_dir / "face_a.jpg", **WIN, dpi=72, crop_zoom=1.5)
        assert nah.image.size == basis.image.size
        assert nah.image.tobytes() != basis.image.tobytes()

    def test_ohne_korrektur_unveraendert(self, faces_dir):
        a = process_photo(faces_dir / "face_b.jpg", **WIN, dpi=72)
        b = process_photo(faces_dir / "face_b.jpg", **WIN, dpi=72,
                          crop_offset=(0.0, 0.0), crop_zoom=1.0)
        assert a.image.tobytes() == b.image.tobytes()

    def test_offset_bei_fallback(self, faces_dir):
        basis = process_photo(faces_dir / "noface.jpg", **WIN, dpi=72)
        verschoben = process_photo(faces_dir / "noface.jpg", **WIN, dpi=72,
                                   crop_offset=(0.2, 0.1))
        assert verschoben.image.size == basis.image.size
        assert verschoben.image.tobytes() != basis.image.tobytes()


class TestPipelineOverride:
    def test_gespeicherte_korrektur_wirkt(self, settings, data_dir, tmp_path):
        testdaten = create_test_data(tmp_path)
        profile = create_default_profile("Korrektur")
        settings.output["dpi"] = 72
        settings.data["crop_overrides"] = {"MÜLLER ANNA.jpg": {"offset_x": 0.25,
                                                               "offset_y": 0.0,
                                                               "zoom": 1.2}}
        result = run_generation(
            settings, profile, profile.active_layout(),
            testdaten["input_dir"], testdaten["excel_path"], tmp_path / "out",
        )
        record = next(r for r in result.records if r.person.nachname == "Müller")
        assert record.photo is not None and record.photo.image is not None
        # Ohne Korrektur wäre das Ergebnis anders:
        basis = process_photo(record.photo_path, window_w_mm=27, window_h_mm=36, dpi=72)
        assert record.photo.image.tobytes() != basis.image.tobytes()

    def test_ohne_override_identisch(self, settings, data_dir, tmp_path):
        testdaten = create_test_data(tmp_path)
        profile = create_default_profile("KeineKorrektur")
        settings.output["dpi"] = 72
        result = run_generation(
            settings, profile, profile.active_layout(),
            testdaten["input_dir"], testdaten["excel_path"], tmp_path / "out",
        )
        record = next(r for r in result.records if r.person.nachname == "Müller")
        basis = process_photo(record.photo_path, window_w_mm=27, window_h_mm=36, dpi=72)
        assert record.photo.image.tobytes() == basis.image.tobytes()
