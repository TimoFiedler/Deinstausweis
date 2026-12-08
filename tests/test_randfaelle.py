"""Randfälle, die in den anderen Modultests nicht abgedeckt sind.

Sehr kleine Bilder, defekte Fotodateien und der Foto-Verbrauch bei
zwei Personen mit IDENTISCHEM Namen (jedes Foto nur einmal).
"""

from __future__ import annotations

from PIL import Image

from dienstausweis.photo import process_photo
from dienstausweis.pipeline import run_generation
from dienstausweis.profiles_io import create_default_profile

WIN = {"window_w_mm": 27.0, "window_h_mm": 36.0}


class TestKleineUndDefekteBilder:
    def test_winziges_bild_liefert_fehler(self, tmp_path):
        pfad = tmp_path / "winzig.png"
        Image.new("RGB", (5, 5), (200, 100, 50)).save(pfad)
        ergebnis = process_photo(pfad, **WIN, dpi=72)
        assert ergebnis.status == "error"
        assert "klein" in ergebnis.message

    def test_sehr_kleines_bild_laeuft_durch(self, tmp_path):
        pfad = tmp_path / "klein.png"
        Image.new("RGB", (30, 30), (200, 100, 50)).save(pfad)
        ergebnis = process_photo(pfad, **WIN, dpi=72)
        assert ergebnis.status in ("ok", "pruefen")
        assert ergebnis.image is not None

    def test_defekte_datei(self, tmp_path):
        pfad = tmp_path / "kaputt.jpg"
        pfad.write_bytes(b"\xff\xd8garbage-kein-bild")
        ergebnis = process_photo(pfad, **WIN, dpi=72)
        assert ergebnis.status == "error"
        assert "geladen" in ergebnis.message

    def test_leere_datei(self, tmp_path):
        pfad = tmp_path / "leer.png"
        pfad.write_bytes(b"")
        ergebnis = process_photo(pfad, **WIN, dpi=72)
        assert ergebnis.status == "error"


class TestGleicheNamen:
    def test_jedes_foto_wird_nur_einmal_verwendet(self, settings, data_dir, tmp_path,
                                                  write_xlsx):
        """Zwei Personen 'Müller Anna' bekommen verschiedene Fotos."""
        from shutil import copyfile

        from dienstausweis import paths

        input_dir = tmp_path / "input"
        input_dir.mkdir()
        quelle = paths.faces_dir() / "face_a.jpg"
        copyfile(quelle, input_dir / "MÜLLER ANNA.jpg")
        copyfile(quelle, input_dir / "MÜLLER_ANNA.jpg")   # Trennzeichen-Variante

        excel = write_xlsx(tmp_path / "m.xlsx", {"Mitarbeiter": [
            ["Nachname", "Vorname", "Zugehörigkeit"],
            ["Müller", "Anna", "Musterwerk"],
            ["Müller", "Anna", "Musterwerk"],
        ]})

        profile = create_default_profile("Doppel")
        settings.output["dpi"] = 72
        ergebnis = run_generation(
            settings, profile, profile.active_layout(),
            input_dir, excel, tmp_path / "out")

        assert len(ergebnis.records) == 2
        pfade = [r.photo_path for r in ergebnis.records]
        assert all(pfade), "beide Personen brauchen ein Foto"
        assert len(set(pfade)) == 2, f"Foto doppelt verwendet: {pfade}"
